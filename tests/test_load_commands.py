import json
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase

from dj_skills.management.commands import load_cognitive_distortions, load_emotions
from dj_skills.models import CheckIn, CognitiveDistortion, Emotion


class LoadCommandMixin:
    """Behaviour both load commands share."""

    command = ""
    model = None
    key = ""  # top-level JSON key that holds the rows
    shipped_count = 0
    row = {}  # a minimal valid row

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "data.json"

    def load(self, data=None, **options):
        """Run the command on ``data`` (or the shipped file) and return its output."""
        if data is not None:
            text = data if isinstance(data, str) else json.dumps(data)
            self.path.write_text(text, encoding="utf-8")
            options["file"] = str(self.path)
        out = StringIO()
        call_command(self.command, stdout=out, **options)
        return out.getvalue()

    def assertRejected(self, data, *messages):
        with self.assertRaises(CommandError) as caught:
            self.load(data)
        for message in messages:
            self.assertIn(message, str(caught.exception))
        self.assertEqual(self.model.objects.count(), 0)

    def test_shipped_file_loads_and_reloads_without_duplicates(self):
        self.assertIn(f"{self.shipped_count} created, 0 updated, 0 unchanged", self.load())
        self.assertIn(f"0 created, 0 updated, {self.shipped_count} unchanged", self.load())
        self.assertEqual(self.model.objects.count(), self.shipped_count)

    def test_accepts_object_or_bare_list(self):
        self.assertIn("1 created", self.load({self.key: [self.row]}))
        self.assertIn("1 unchanged", self.load([self.row]))

    def test_changed_row_is_updated_in_place(self):
        self.load([self.row])
        pk = self.model.objects.get().pk
        self.assertIn("1 updated", self.load([{**self.row, "description": "New text"}]))
        obj = self.model.objects.get()
        self.assertEqual((obj.pk, obj.description), (pk, "New text"))

    def test_extra_rows_stay_unless_pruned(self):
        self.load([self.row, {**self.row, "name": "Extra"}])
        self.assertIn("0 pruned", self.load([self.row]))
        self.assertEqual(self.model.objects.count(), 2)
        self.assertIn("1 pruned", self.load([self.row], prune=True))
        self.assertEqual(self.model.objects.get().name, self.row["name"])

    def test_dry_run_saves_nothing(self):
        self.load([{**self.row, "name": "Extra"}])
        output = self.load([self.row], dry_run=True, prune=True)
        self.assertIn("DRY RUN", output)
        self.assertIn("1 created", output)
        self.assertIn("1 pruned", output)
        self.assertEqual(self.model.objects.get().name, "Extra")

    def test_prune_never_removes_rows_used_in_check_ins(self):
        self.load([self.row])
        self.use_in_check_in(self.model.objects.get())
        with self.assertRaisesMessage(CommandError, "Nothing was changed"):
            self.load([{**self.row, "name": "Other"}], prune=True)
        self.assertEqual(self.model.objects.get().name, self.row["name"])
        self.assertEqual(CheckIn.objects.count(), 1)

    def test_missing_file(self):
        with self.assertRaisesMessage(CommandError, "File not found"):
            self.load(file=str(self.path))

    def test_invalid_json(self):
        self.assertRejected("{oops", "Invalid JSON")

    def test_every_bad_row_is_reported_and_nothing_is_saved(self):
        self.assertRejected(
            [
                self.row,
                self.row,
                {"description": "no name"},
                {**self.row, "name": "Odd one", "category": "bad-cat", "valence": "bad-val"},
            ],
            "row 2: duplicate name",
            "row 3: missing name",
            "Odd one",
            "bad-cat",
            "bad-val",
        )


class LoadEmotionsTests(LoadCommandMixin, TestCase):
    command = "load_emotions"
    model = Emotion
    key = "emotions"
    shipped_count = 43
    row = {"name": "Joy", "category": "enjoyment", "valence": "positive"}

    def use_in_check_in(self, emotion):
        CheckIn.objects.create(user=get_user_model().objects.create_user("tiny"), emotion=emotion)


class LoadCognitiveDistortionsTests(LoadCommandMixin, TestCase):
    command = "load_cognitive_distortions"
    model = CognitiveDistortion
    key = "distortions"
    shipped_count = 25
    row = {
        "name": "Mind reading",
        "category": "assumptions",
        "tier": "core",
        "description": "Assuming you know what others think.",
    }

    @classmethod
    def setUpTestData(cls):
        call_command("load_emotions", stdout=StringIO())

    def use_in_check_in(self, distortion):
        CheckIn.objects.create(
            user=get_user_model().objects.create_user("tiny"),
            emotion=Emotion.objects.first(),
            distortion=distortion,
        )

    def related(self):
        return [e.name for e in CognitiveDistortion.objects.get().related_emotions.all()]

    def test_related_emotions_are_linked_and_updated(self):
        self.load([{**self.row, "related_emotions": ["Shame", "Anxiety"]}])
        self.assertEqual(self.related(), ["Anxiety", "Shame"])
        self.assertIn("1 updated", self.load([{**self.row, "related_emotions": ["Anger"]}]))
        self.assertEqual(self.related(), ["Anger"])

    def test_unknown_related_emotion_is_rejected(self):
        self.assertRejected(
            [{**self.row, "related_emotions": ["Anger", "Zest"]}], "Zest", "load_emotions first"
        )

    def test_file_without_rows_is_rejected(self):
        for data in ({}, [], {"distortions": []}, {"distortions": "text"}, '"text"'):
            with self.subTest(data=data):
                self.assertRejected(data, "No cognitive distortions found")

    def test_row_that_is_not_an_object(self):
        self.assertRejected(["Mind reading"], "row 1: missing name")

    def test_model_rules_are_enforced(self):
        self.assertRejected([{**self.row, "tier": "bad-tier"}], "tier", "bad-tier")
        self.assertRejected([{**self.row, "description": ""}], "description")
        self.assertRejected([{**self.row, "name": "x" * 81}], "name")


class ShippedDataTests(SimpleTestCase):
    """The JSON files that ship with the package are complete and consistent."""

    def test_emotions(self):
        data = json.loads(load_emotions.DEFAULT_FILE.read_text(encoding="utf-8"))
        self.assertEqual(set(data["categories"]), set(Emotion.Category.values))
        for row in data["emotions"]:
            with self.subTest(name=row["name"]):
                self.assertLessEqual(set(row["sources"]), set(data["sources"]))

    def test_cognitive_distortions(self):
        path = load_cognitive_distortions.DEFAULT_FILE
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(data["categories"]), set(CognitiveDistortion.Category.values))
        self.assertEqual(set(data["tiers"]), set(CognitiveDistortion.Tier.values))
        emotion_file = json.loads(load_emotions.DEFAULT_FILE.read_text(encoding="utf-8"))
        emotions = {row["name"] for row in emotion_file["emotions"]}
        clinical = set(data["sources"]) - {"mckay"}
        for row in data["distortions"]:
            with self.subTest(name=row["name"]):
                self.assertEqual(
                    set(row), {"name", "related_emotions", *load_cognitive_distortions.FIELDS}
                )
                self.assertLessEqual(set(row["related_emotions"]), emotions)
                for field in (
                    "description",
                    "example",
                    "challenge",
                    "related_emotions",
                    "sources",
                ):
                    self.assertTrue(row[field])
                self.assertLessEqual(set(row["sources"]), set(data["sources"]))
                # The tier must follow from the sources.
                count = len(clinical & set(row["sources"]))
                tier = "core" if count >= 3 else "extended" if count else "popular"
                self.assertEqual(row["tier"], tier)
