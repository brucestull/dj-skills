import csv
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from dj_skills.daily import todays_pick
from dj_skills.models import CheckIn, CognitiveDistortion, DailyPick, Emotion, Skill

NOW = datetime(2026, 12, 16, 17, tzinfo=timezone.utc)  # Wednesday noon in New York


class WebTestCase(TestCase):
    """The shipped lists, two users, and a clock that stands still."""

    @classmethod
    def setUpTestData(cls):
        call_command("load_emotions", stdout=StringIO())
        call_command("load_cognitive_distortions", stdout=StringIO())
        cls.user = get_user_model().objects.create_user("tiny")
        cls.other = get_user_model().objects.create_user("other")
        cls.joy = Emotion.objects.get(name="Joy")
        cls.relief = Emotion.objects.get(name="Relief")
        cls.mind_reading = CognitiveDistortion.objects.get(name="Mind reading")

    def setUp(self):
        self.client.force_login(self.user)
        clock = mock.patch("django.utils.timezone.now", return_value=NOW)
        self.clock = clock.start()
        self.addCleanup(clock.stop)

    def url(self, name, *args):
        return reverse(f"skills:{name}", args=args)

    def get(self, name, *args, **params):
        response = self.client.get(self.url(name, *args), params)
        self.assertEqual(response.status_code, 200)
        return response

    def entry(self, days_ago=0, user=None, emotion=None, **kwargs):
        return CheckIn.objects.create(
            user=user or self.user,
            emotion=emotion or self.joy,
            created_at=NOW - timedelta(days=days_ago),
            **kwargs,
        )


class AccessTests(WebTestCase):
    def test_every_page_needs_a_login_and_is_not_cached(self):
        entry = self.entry()
        skill = Skill.objects.create(user=self.user, name="Mine")
        pages = [
            ("today",),
            ("check-in",),
            ("check-in-edit", entry.pk),
            ("history",),
            ("download",),
            ("emotions",),
            ("emotion", self.joy.pk),
            ("distortions",),
            ("distortion", self.mind_reading.pk),
            ("my-skills",),
            ("skill-add",),
            ("skill-edit", skill.pk),
        ]
        for page in pages:
            with self.subTest(page=page):
                self.assertIn("no-store", self.get(*page).headers["Cache-Control"])
        self.client.logout()
        for page in [*pages, ("random-emotion",), ("random-distortion",)]:
            with self.subTest(page=page):
                response = self.client.get(self.url(*page))
                self.assertIn("/admin/login/", response.url)

    def test_changes_need_post(self):
        entry = self.entry()
        skill = Skill.objects.create(user=self.user, name="Mine")
        for page in [
            ("quick-check-in",),
            ("check-in-delete", entry.pk),
            ("skill-delete", skill.pk),
        ]:
            with self.subTest(page=page):
                self.assertEqual(self.client.get(self.url(*page)).status_code, 405)

    def test_other_peoples_rows_are_not_found(self):
        entry = self.entry(user=self.other, note="secret words")
        skill = Skill.objects.create(user=self.other, name="Theirs")
        for method in ("get", "post"):
            for page in [("check-in-edit", entry.pk), ("skill-edit", skill.pk)]:
                with self.subTest(page=page, method=method):
                    response = getattr(self.client, method)(self.url(*page))
                    self.assertEqual(response.status_code, 404)
        for page in [("check-in-delete", entry.pk), ("skill-delete", skill.pk)]:
            with self.subTest(page=page):
                self.assertEqual(self.client.post(self.url(*page)).status_code, 404)
        self.assertTrue(CheckIn.objects.filter(pk=entry.pk).exists())
        self.assertTrue(Skill.objects.filter(pk=skill.pk).exists())

    def test_other_peoples_rows_are_not_shown(self):
        entry = self.entry(user=self.other, note="secret words")
        Skill.objects.create(user=self.other, name="Theirs")
        self.assertIsNone(self.get("today", saved=entry.pk).context["saved"])
        self.assertNotContains(self.get("today"), "Theirs")
        self.assertNotContains(self.get("my-skills"), "Theirs")
        self.assertNotContains(self.get("history", range="all"), "secret words")
        self.assertNotContains(self.get("download"), "secret words")

    def test_notes_are_escaped(self):
        self.entry(note="<script>alert(1)</script>")
        self.assertNotContains(self.get("history"), "<script>")


class TodayTests(WebTestCase):
    def test_shows_the_saved_pick(self):
        DailyPick.objects.create(
            date="2026-12-16", emotion=self.relief, distortion=self.mind_reading
        )
        response = self.get("today")
        self.assertContains(response, "Wednesday, December 16")
        self.assertContains(response, "Emotion of the day")
        self.assertContains(response, self.relief.description)
        self.assertContains(response, self.mind_reading.challenge)
        self.assertContains(response, "All 43 emotions")

    def test_show_me_another_does_not_change_the_pick(self):
        pick = todays_pick()
        response = self.get("today", another=1)
        self.assertContains(response, "Another emotion")
        self.assertNotEqual(response.context["emotion"], pick.emotion)
        self.assertEqual(todays_pick().emotion, pick.emotion)

    def test_last_seven_days(self):
        self.entry(days_ago=7)
        self.entry(days_ago=6)
        self.entry()
        self.clock.return_value = NOW
        self.entry(emotion=self.relief)
        week = self.get("today").context["week"]
        self.assertEqual([d["date"].day for d in week], [10, 11, 12, 13, 14, 15, 16])
        self.assertEqual([bool(d["latest"]) for d in week], [True] + [False] * 5 + [True])
        self.assertEqual(week[-1]["latest"].emotion, self.relief)
        self.assertEqual(week[-1]["more"], 1)

    def test_lists_first_five_skills(self):
        for n in range(6):
            Skill.objects.create(user=self.user, name=f"Skill number {n}")
        response = self.get("today")
        self.assertContains(response, "Skill number 4")
        self.assertNotContains(response, "Skill number 5")
        self.assertContains(response, "See all 6")

    def test_empty_database(self):
        Emotion.objects.all().delete()
        CognitiveDistortion.objects.all().delete()
        self.assertContains(self.get("today"), "load_emotions")


class QuickCheckInTests(WebTestCase):
    def tap(self, emotion):
        return self.client.post(self.url("quick-check-in"), {"emotion": emotion}, follow=True)

    def test_one_tap_saves_and_can_be_undone(self):
        response = self.tap(self.joy.pk)
        entry = CheckIn.objects.get()
        self.assertEqual((entry.user, entry.emotion), (self.user, self.joy))
        self.assertContains(response, "Saved: Joy")
        self.assertContains(response, self.url("check-in-edit", entry.pk))
        response = self.client.post(self.url("check-in-delete", entry.pk), {"next": "today"})
        self.assertRedirects(response, self.url("today"))
        self.assertFalse(CheckIn.objects.exists())

    def test_double_tap_saves_once(self):
        self.tap(self.joy.pk)
        self.clock.return_value = NOW + timedelta(seconds=2)
        self.tap(self.joy.pk)
        self.assertEqual(CheckIn.objects.count(), 1)
        self.tap(self.relief.pk)
        self.clock.return_value = NOW + timedelta(minutes=1)
        self.tap(self.joy.pk)
        self.assertEqual(CheckIn.objects.count(), 3)

    def test_bad_emotion(self):
        for value in ("", "joy", "999999"):
            with self.subTest(value=value):
                self.assertEqual(self.tap(value).status_code, 404)

    def test_bad_saved_parameter_is_ignored(self):
        self.assertNotContains(self.get("today", saved="x"), "Saved:")


class CheckInFormTests(WebTestCase):
    def test_emotion_alone_is_enough(self):
        response = self.client.post(
            self.url("check-in"),
            {"emotion": self.joy.pk, "strength": "", "distortion": "", "note": ""},
            follow=True,
        )
        entry = CheckIn.objects.get()
        self.assertEqual((entry.user, entry.strength, entry.distortion), (self.user, "", None))
        self.assertContains(response, "Saved: Joy")

    def test_all_fields(self):
        data = {
            "emotion": self.joy.pk,
            "strength": "strong",
            "distortion": self.mind_reading.pk,
            "note": "A note",
            "user": self.other.pk,
        }
        self.client.post(self.url("check-in"), data)
        entry = CheckIn.objects.get()
        self.assertEqual(entry.user, self.user)
        self.assertEqual((entry.strength, entry.note), ("strong", "A note"))
        self.assertEqual(entry.distortion, self.mind_reading)

    def test_missing_emotion_keeps_the_other_answers(self):
        response = self.client.post(self.url("check-in"), {"strength": "light", "note": "Keep me"})
        self.assertContains(response, "Choose an emotion")
        self.assertContains(response, "Keep me")
        self.assertContains(response, 'value="light" checked')
        self.assertFalse(CheckIn.objects.exists())

    def test_every_choice_is_offered_once(self):
        html = self.get("check-in").content.decode()
        self.assertEqual(html.count('name="emotion"'), 43)
        self.assertEqual(html.count('name="distortion"'), 26)  # 25 and "none"

    def test_links_choose_in_advance_and_open_the_long_list(self):
        rare = CognitiveDistortion.objects.get(name="Tunnel vision")
        response = self.get("check-in", emotion=self.relief.pk, distortion=rare.pk)
        self.assertContains(response, f'value="{self.relief.pk}" checked')
        self.assertContains(response, f'value="{rare.pk}" checked')
        self.assertTrue(response.context["more_emotions_open"])
        self.assertTrue(response.context["more_distortions_open"])
        self.assertFalse(response.context["no_distortion"])

    def test_most_used_thinking_traps_come_first(self):
        def first():
            return [o["label"] for o in self.get("check-in").context["quick_distortions"]]

        self.assertEqual(first()[:2], ["All-or-nothing thinking", "Mental filter"])
        self.entry(distortion=CognitiveDistortion.objects.get(name="Tunnel vision"))
        self.assertEqual(first()[:2], ["Tunnel vision", "All-or-nothing thinking"])
        self.assertEqual(len(first()), 6)

    def test_change_keeps_the_time(self):
        entry = self.entry(days_ago=3, strength="light")
        page = self.get("check-in-edit", entry.pk)
        self.assertContains(page, "Sunday, December 13")
        self.assertContains(page, f'value="{self.joy.pk}" checked')
        self.client.post(self.url("check-in-edit", entry.pk), {"emotion": self.relief.pk})
        entry.refresh_from_db()
        self.assertEqual(entry.emotion, self.relief)
        self.assertEqual(entry.created_at, NOW - timedelta(days=3))

    def test_delete_goes_back_to_history(self):
        response = self.client.post(self.url("check-in-delete", self.entry().pk))
        self.assertRedirects(response, self.url("history"))


class HistoryTests(WebTestCase):
    def total(self, **params):
        return self.get("history", **params).context["entries"].paginator.count

    def test_ranges(self):
        for days in (0, 6, 7, 29, 30):
            self.entry(days_ago=days)
        for value, expected in [("7", 2), ("30", 4), ("all", 5), ("nonsense", 4)]:
            with self.subTest(range=value):
                self.assertEqual(self.total(range=value), expected)

    def test_day_uses_local_time(self):
        # 04:30 UTC on the 16th is still 11:30 PM on the 15th in New York.
        late = datetime(2026, 12, 16, 4, 30, tzinfo=timezone.utc)
        CheckIn.objects.create(user=self.user, emotion=self.joy, created_at=late)
        self.assertEqual(self.total(day="2026-12-15"), 1)
        self.assertEqual(self.total(day="2026-12-16"), 0)
        self.assertContains(self.get("history"), "Dec 15, 11:30 PM")
        # Midnight belongs to the new day only.
        midnight = datetime(2026, 12, 16, 5, tzinfo=timezone.utc)
        CheckIn.objects.create(user=self.user, emotion=self.joy, created_at=midnight)
        self.assertEqual(self.total(day="2026-12-15"), 1)
        self.assertEqual(self.total(day="2026-12-16"), 1)

    def test_calendar(self):
        self.entry(days_ago=2)
        self.entry(days_ago=2)
        response = self.get("history")
        days = [c for week in response.context["weeks"] for c in week if c["in_month"]]
        self.assertEqual(len(days), 31)
        self.assertEqual([(c["date"].day, c["count"]) for c in days if c["count"]], [(14, 2)])
        self.assertEqual([c["date"].day for c in days if c["is_today"]], [16])
        self.assertContains(response, "December 14: 2 check-ins")

    def test_month_links_and_bad_dates(self):
        response = self.get("history", month="2027-01")
        self.assertContains(response, "January 2027")
        self.assertContains(response, "month=2026-12")
        self.assertContains(response, "month=2027-02")
        for bad in ("2026-13", "x", "0001-01"):
            with self.subTest(month=bad):
                self.assertContains(self.get("history", month=bad, day=bad), "December 2026")

    def test_counts(self):
        self.entry(distortion=self.mind_reading)
        self.entry()
        self.entry(emotion=self.relief)
        context = self.get("history").context
        self.assertEqual(
            context["emotions"],
            [
                {"name": "Joy", "total": 2, "width": 100},
                {"name": "Relief", "total": 1, "width": 50},
            ],
        )
        self.assertEqual([r["name"] for r in context["distortions"]], ["Mind reading"])

    def test_long_lists_are_split_into_pages(self):
        for _ in range(26):
            self.entry()
        self.assertContains(self.get("history", range="7"), "range=7&amp;page=2")
        self.assertContains(self.get("history", range="7", page=2), "Newer")
        self.assertContains(self.get("history", day="2026-12-16"), "day=2026-12-16&amp;page=2")

    def test_download(self):
        self.entry(strength="medium", distortion=self.mind_reading, note="One, two")
        self.entry(days_ago=400)
        response = self.get("download")
        self.assertIn("check-ins-2026-12-16.csv", response.headers["Content-Disposition"])
        rows = list(csv.reader(StringIO(response.content.decode())))
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            rows[1], ["2026-12-16", "12:00", "Joy", "Medium", "Mind reading", "One, two"]
        )
        self.assertEqual(rows[2][4], "")


class ExploreTests(WebTestCase):
    def names(self, page, **params):
        return [i.name for i in self.get(page, **params).context["items"]]

    def test_lists_and_filters(self):
        self.assertEqual(len(self.names("emotions")), 43)
        self.assertEqual(len(self.names("distortions")), 25)
        self.assertEqual(
            self.names("emotions", category="fear", valence="negative"),
            ["Anxiety", "Fear", "Horror"],
        )
        self.assertEqual(len(self.names("distortions", tier="core")), 14)
        self.assertEqual(len(self.names("distortions", tier="nonsense")), 25)
        self.assertContains(
            self.get("emotions", category="fear", valence="positive"), "Nothing matches"
        )

    def test_filter_buttons_combine_and_show_counts(self):
        response = self.get("distortions", tier="core")
        tier, category = response.context["groups"]
        self.assertEqual([o["label"] for o in tier["options"] if o["active"]], ["Core"])
        self.assertEqual([o.get("count") for o in tier["options"]], [None, 14, 6, 5])
        self.assertEqual(tier["options"][0]["url"], self.url("distortions"))
        self.assertIn("tier=core&category=extremes", category["options"][1]["url"])

    def test_pick_one_for_me(self):
        for page, params, field in [
            ("random-emotion", {"category": "fear"}, "category"),
            ("random-distortion", {"tier": "popular"}, "tier"),
        ]:
            with self.subTest(page=page):
                response = self.client.get(self.url(page), params, follow=True)
                item = response.context[page.removeprefix("random-")]
                self.assertEqual(getattr(item, field), params[field])
        response = self.client.get(self.url("random-emotion"), {"category": "x"})
        self.assertRedirects(response, self.url("emotions"))

    def test_emotion_detail(self):
        response = self.get("emotion", Emotion.objects.get(name="Anxiety").pk)
        self.assertContains(response, "Catastrophizing")  # linked thinking trap
        self.assertContains(response, "Horror")  # same family
        self.assertContains(response, "Richard Lazarus")

    def test_distortion_detail(self):
        response = self.get("distortion", self.mind_reading.pk)
        self.assertContains(response, self.mind_reading.challenge)
        self.assertContains(response, "Awkwardness")  # linked emotion
        self.assertContains(response, "Fortune telling")  # same family
        self.assertContains(response, f"?distortion={self.mind_reading.pk}")


class MySkillsTests(WebTestCase):
    def test_add_change_and_delete(self):
        add = self.url("skill-add")
        self.assertContains(self.client.post(add, {"name": ""}), "This field is required")
        response = self.client.post(add, {"name": "Soldering", "user": self.other.pk}, follow=True)
        self.assertContains(response, "Soldering")
        skill = Skill.objects.get()
        self.assertEqual(skill.user, self.user)

        self.assertContains(self.get("skill-edit", skill.pk), "Change skill")
        data = {"name": "Welding", "description": "MIG"}
        self.client.post(self.url("skill-edit", skill.pk), data)
        skill.refresh_from_db()
        self.assertEqual((skill.name, skill.description), ("Welding", "MIG"))

        response = self.client.post(self.url("skill-delete", skill.pk))
        self.assertRedirects(response, self.url("my-skills"))
        self.assertFalse(Skill.objects.exists())
