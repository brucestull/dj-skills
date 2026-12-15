from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from dj_skills.models import CognitiveDistortion, Emotion, Skill


class SkillModelTests(TestCase):
    def test_str_and_reverse_relation(self):
        user = get_user_model().objects.create_user("tiny")
        skill = Skill.objects.create(user=user, name="Soldering")
        self.assertEqual(str(skill), "Soldering")
        self.assertEqual(list(user.skills.all()), [skill])


class EmotionModelTests(TestCase):
    def test_str_and_ordering(self):
        for name, category in [("Joy", "enjoyment"), ("Fear", "fear"), ("Anger", "anger")]:
            Emotion.objects.create(name=name, category=category, valence="negative")
        self.assertEqual([str(e) for e in Emotion.objects.all()], ["Anger", "Joy", "Fear"])


class CognitiveDistortionModelTests(TestCase):
    def make(self, **kwargs):
        values = {
            "name": "Mind reading",
            "category": "assumptions",
            "tier": "core",
            "description": "Assuming you know what others think.",
            **kwargs,
        }
        return CognitiveDistortion(**values)

    def test_str(self):
        self.assertEqual(str(self.make()), "Mind reading")

    def test_defaults(self):
        obj = self.make()
        obj.full_clean()
        obj.save()
        obj.refresh_from_db()
        self.assertEqual(obj.valence, "negative")
        self.assertEqual(obj.sources, [])
        self.assertEqual((obj.also_known_as, obj.example, obj.challenge), ("", "", ""))

    def test_name_is_unique(self):
        self.make().save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make().save()

    def test_choices_and_description_are_validated(self):
        for field in ("category", "valence", "tier", "description"):
            with self.subTest(field=field), self.assertRaises(ValidationError) as caught:
                self.make(**{field: "" if field == "description" else "nope"}).full_clean()
            self.assertEqual(list(caught.exception.message_dict), [field])

    def test_ordered_by_category_then_name(self):
        self.make(name="Mental filter", category="filtering").save()
        self.make(name="Mind reading").save()
        self.make(name="Fortune telling").save()
        self.assertEqual(
            [d.name for d in CognitiveDistortion.objects.all()],
            ["Fortune telling", "Mind reading", "Mental filter"],
        )


class MigrationTests(TestCase):
    def test_no_missing_migrations(self):
        call_command("makemigrations", "dj_skills", check=True, dry_run=True, stdout=StringIO())
