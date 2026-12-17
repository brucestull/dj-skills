from datetime import datetime, timezone
from unittest import mock

from django.test import TestCase, override_settings

from dj_skills.conf import local_today
from dj_skills.daily import todays_pick
from dj_skills.models import CognitiveDistortion, DailyPick, Emotion


def on(day, hour=17):
    """Pretend it is this day in December 2026 (hour in UTC)."""
    now = datetime(2026, 12, day, hour, tzinfo=timezone.utc)
    return mock.patch("django.utils.timezone.now", return_value=now)


class LocalTodayTests(TestCase):
    def test_a_day_starts_at_local_midnight(self):
        with on(16, hour=4):  # 11 PM on the 15th in New York
            self.assertEqual(local_today().day, 15)
        with on(16, hour=5):  # midnight in New York
            self.assertEqual(local_today().day, 16)

    @override_settings(DJ_SKILLS_TIME_ZONE=None, TIME_ZONE="UTC")
    def test_falls_back_to_the_project_time_zone(self):
        with on(16, hour=4):
            self.assertEqual(local_today().day, 16)


class DailyPickTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in "ABCD":
            Emotion.objects.create(name=name, category="fear", valence="negative")
        CognitiveDistortion.objects.create(
            name="Only one", category="filtering", tier="core", description="Text"
        )

    def test_same_pick_all_day(self):
        with on(1):
            first = todays_pick()
            self.assertEqual({todays_pick().emotion for _ in range(10)}, {first.emotion})
        self.assertEqual(DailyPick.objects.count(), 1)
        self.assertEqual(str(first), "Daily pick for 2026-12-01")

    def test_every_emotion_once_per_round_and_no_repeat_between_rounds(self):
        names = []
        for day in range(1, 25):
            with on(day):
                names.append(todays_pick().emotion.name)
        for start in range(0, 24, 4):
            self.assertEqual(sorted(names[start : start + 4]), list("ABCD"))
        self.assertTrue(all(a != b for a, b in zip(names, names[1:])))

    def test_list_with_one_item_repeats(self):
        for day in (1, 2):
            with on(day):
                self.assertEqual(todays_pick().distortion.name, "Only one")

    def test_choice_made_in_the_admin_is_kept(self):
        chosen = Emotion.objects.get(name="C")
        DailyPick.objects.create(date="2026-12-01", emotion=chosen)
        with on(1):
            pick = todays_pick()
        self.assertEqual(pick.emotion, chosen)
        self.assertIsNotNone(pick.distortion)

    def test_removed_emotion_is_replaced(self):
        with on(1):
            gone = todays_pick().emotion
            gone.delete()
            self.assertNotIn(todays_pick().emotion, (None, gone))

    def test_empty_lists(self):
        Emotion.objects.all().delete()
        CognitiveDistortion.objects.all().delete()
        pick = todays_pick()
        self.assertIsNone(pick.emotion)
        self.assertIsNone(pick.distortion)
