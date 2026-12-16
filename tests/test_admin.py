from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from dj_skills.models import CheckIn, CognitiveDistortion, DailyPick, Emotion, Skill


class AdminTests(TestCase):
    """Every model is registered, and its list, search, add and change pages work."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser("admin")
        cls.rows = [
            Skill.objects.create(user=cls.user, name="Findable skill"),
            Emotion.objects.create(name="Findable emotion", category="fear", valence="negative"),
            CognitiveDistortion.objects.create(
                name="Findable distortion",
                category="filtering",
                tier="core",
                description="Text",
            ),
        ]

    def setUp(self):
        self.client.force_login(self.user)

    def test_list_search_finds_the_row(self):
        for obj in self.rows:
            with self.subTest(model=obj._meta.model_name):
                url = reverse(f"admin:dj_skills_{obj._meta.model_name}_changelist")
                self.assertContains(self.client.get(url, {"q": "findable"}), obj.name)
                self.assertNotContains(self.client.get(url, {"q": "zzz"}), obj.name)

    def test_add_and_change_pages_open(self):
        for obj in self.rows:
            with self.subTest(model=obj._meta.model_name):
                base = f"admin:dj_skills_{obj._meta.model_name}"
                self.assertEqual(self.client.get(reverse(f"{base}_add")).status_code, 200)
                response = self.client.get(reverse(f"{base}_change", args=[obj.pk]))
                self.assertContains(response, obj.name)

    def test_daily_pick_can_be_changed(self):
        pick = DailyPick.objects.create(date="2026-12-16")
        url = reverse("admin:dj_skills_dailypick_change", args=[pick.pk])
        response = self.client.post(url, {"date": "2026-12-16", "emotion": self.rows[1].pk})
        self.assertEqual(response.status_code, 302)
        listing = self.client.get(reverse("admin:dj_skills_dailypick_changelist"))
        self.assertContains(listing, "Findable emotion")

    def test_check_ins_stay_private(self):
        self.assertFalse(admin.site.is_registered(CheckIn))
        owner = get_user_model().objects.create_user("owner")
        CheckIn.objects.create(user=owner, emotion=self.rows[1], note="secret words")
        # Deleting the emotion or the user lists what is attached, without the content.
        for url in (
            reverse("admin:dj_skills_emotion_delete", args=[self.rows[1].pk]),
            reverse("admin:auth_user_delete", args=[owner.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Check-in")
                self.assertNotContains(response, "secret words")

    def test_distortion_filters(self):
        url = reverse("admin:dj_skills_cognitivedistortion_changelist")
        for query, shown in [
            ({"category__exact": "filtering"}, True),
            ({"valence__exact": "positive"}, False),
            ({"tier__exact": "popular"}, False),
        ]:
            with self.subTest(query=query):
                response = self.client.get(url, query)
                self.assertEqual(response.context["cl"].result_count, int(shown))
