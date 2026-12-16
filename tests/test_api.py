from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import RequestFactory, SimpleTestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from dj_skills.models import CognitiveDistortion, Emotion, Skill
from dj_skills.permissions import IsOwner


class SkillApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user("tiny")
        cls.other = User.objects.create_user("other")
        cls.mine = Skill.objects.create(user=cls.user, name="Mine")
        cls.theirs = Skill.objects.create(user=cls.other, name="Theirs")
        cls.list_url = reverse("dj_skills:skill-list")

    def detail(self, skill):
        return reverse("dj_skills:skill-detail", args=[skill.pk])

    def test_login_required(self):
        self.assertIn(self.client.get(self.list_url).status_code, (401, 403))

    def test_list_shows_only_own_skills(self):
        self.client.force_authenticate(self.user)
        self.assertEqual([s["name"] for s in self.client.get(self.list_url).json()], ["Mine"])

    def test_create_belongs_to_the_logged_in_user(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.list_url, {"name": "New", "user": self.other.pk})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Skill.objects.get(name="New").user, self.user)

    def test_update_and_delete_own_skill(self):
        self.client.force_authenticate(self.user)
        url = self.detail(self.mine)
        self.assertEqual(self.client.patch(url, {"name": "Renamed"}).json()["name"], "Renamed")
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Skill.objects.filter(pk=self.mine.pk).exists())

    def test_other_users_skill_is_not_found(self):
        self.client.force_authenticate(self.user)
        for method in ("get", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(self.detail(self.theirs))
                self.assertEqual(response.status_code, 404)


class IsOwnerTests(SimpleTestCase):
    def test_only_the_owner_passes(self):
        User = get_user_model()
        request = RequestFactory().get("/")
        request.user = User(pk=1)
        self.assertTrue(IsOwner().has_object_permission(request, None, Skill(user_id=1)))
        self.assertFalse(IsOwner().has_object_permission(request, None, Skill(user_id=2)))


class ReferenceApiMixin:
    """Shared checks for the read-only reference lists, run on the shipped data."""

    model = None
    commands = ()
    basename = ""
    display_fields = ()
    filter_cases = ()

    @classmethod
    def setUpTestData(cls):
        for command in cls.commands:
            call_command(command, stdout=StringIO())
        cls.user = get_user_model().objects.create_user("tiny")
        cls.list_url = reverse(f"dj_skills:{cls.basename}-list")

    def names(self, **params):
        response = self.client.get(self.list_url, params)
        self.assertEqual(response.status_code, 200)
        return [row["name"] for row in response.json()]

    def test_login_required(self):
        self.assertIn(self.client.get(self.list_url).status_code, (401, 403))

    def test_list_returns_everything_in_model_order(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.names(), [obj.name for obj in self.model.objects.all()])

    def test_detail_has_every_field_and_labels(self):
        self.client.force_authenticate(self.user)
        obj = self.model.objects.first()
        data = self.client.get(reverse(f"dj_skills:{self.basename}-detail", args=[obj.pk])).json()
        for field in self.model._meta.fields:
            self.assertEqual(data[field.name], getattr(obj, field.name))
        for field in self.display_fields:
            self.assertEqual(data[f"{field}_display"], getattr(obj, f"get_{field}_display")())

    def test_filters(self):
        self.client.force_authenticate(self.user)
        for params, expected in self.filter_cases:
            with self.subTest(params=params):
                self.assertEqual(self.names(**params), expected)

    def test_writes_are_refused(self):
        self.client.force_authenticate(self.user)
        detail = reverse(f"dj_skills:{self.basename}-detail", args=[self.model.objects.first().pk])
        before = self.model.objects.count()
        for method, url in [
            ("post", self.list_url),
            ("put", detail),
            ("patch", detail),
            ("delete", detail),
        ]:
            with self.subTest(method=method):
                response = getattr(self.client, method)(url, {"name": "Nope"})
                self.assertEqual(response.status_code, 405)
        self.assertEqual(self.model.objects.count(), before)


class EmotionApiTests(ReferenceApiMixin, APITestCase):
    model = Emotion
    commands = ["load_emotions"]
    basename = "emotion"
    display_fields = ("category", "valence")
    filter_cases = [
        ({"category": "fear"}, ["Anxiety", "Fear", "Horror"]),
        ({"valence": "mixed"}, ["Craving", "Nostalgia", "Surprise"]),
        ({"category": "fear", "valence": "positive"}, []),
        ({"search": "NOSTALG"}, ["Nostalgia"]),
        ({"search": "puppies"}, ["Adoration"]),
    ]


class CognitiveDistortionApiTests(ReferenceApiMixin, APITestCase):
    model = CognitiveDistortion
    commands = ["load_emotions", "load_cognitive_distortions"]
    basename = "cognitive-distortion"
    display_fields = ("category", "valence", "tier")
    filter_cases = [
        (
            {"category": "filtering"},
            [
                "Disqualifying the positive",
                "Inability to disconfirm",
                "Mental filter",
                "Tunnel vision",
            ],
        ),
        (
            {"category": "filtering", "tier": "extended"},
            ["Inability to disconfirm", "Tunnel vision"],
        ),
        (
            {"valence": "mixed", "tier": "core"},
            ["All-or-nothing thinking", "Magnification and minimization"],
        ),
        ({"valence": "positive"}, []),
        ({"tier": "not-a-tier"}, []),
        # One search per searched field: name, other names, description, example.
        ({"search": "TUNNEL"}, ["Tunnel vision"]),
        ({"search": "dichotomous"}, ["All-or-nothing thinking"]),
        ({"search": "repaid"}, ["Heaven's reward fallacy"]),
        ({"search": "pottery"}, ["Judgment focus"]),
        ({"search": "pottery", "tier": "core"}, []),
    ]

    def test_url(self):
        self.assertEqual(self.list_url, "/api/cognitive-distortions/")

    def test_related_emotions_are_names(self):
        self.client.force_authenticate(self.user)
        row = self.client.get(self.list_url, {"search": "awfulizing"}).json()[0]
        self.assertEqual(row["related_emotions"], ["Anxiety", "Fear"])
