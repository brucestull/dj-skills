from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from dj_skills.models import CognitiveDistortion, Emotion, Skill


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
