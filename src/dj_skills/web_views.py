"""HTML pages: Today, check-in, history, the two reference lists and My skills.

Every page needs a login, is never cached, and works without JavaScript.
"""

import csv
from calendar import Calendar
from collections import Counter
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .conf import during, local_today
from .daily import todays_pick
from .forms import CheckInForm, SkillForm
from .models import CheckIn, CognitiveDistortion, Emotion, Skill

# Fixed, so each button stays in the same place from day to day.
QUICK_EMOTIONS = ["Calmness", "Joy", "Interest", "Anxiety", "Sadness", "Anger"]
# Shown until the user has used others more often.
QUICK_DISTORTIONS = [
    "All-or-nothing thinking",
    "Mental filter",
    "Mind reading",
    "Catastrophizing",
    "Should statements",
    "Personalization",
]
# A second tap on the same emotion within this time is taken as the same tap.
DOUBLE_TAP = timedelta(seconds=10)
RANGES = {"7": "7 days", "30": "30 days", "all": "All"}
PAGE_SIZE = 25

SOURCE_LABELS = {
    "beck": "Aaron Beck",
    "burns": "David Burns",
    "judith_beck": "Judith Beck",
    "cd_quest": "CD-Quest questionnaire",
    "leahy": "Robert Leahy",
    "mckay": "McKay, Davis & Fanning",
    "cowen_keltner_2017": "Cowen & Keltner",
    "geneva_emotion_wheel": "Geneva Emotion Wheel",
    "lazarus_1991": "Richard Lazarus",
    "ekman": "Paul Ekman",
    "fredrickson": "Barbara Fredrickson",
}


def page(view):
    """Login required and never cached: these pages show private entries."""
    return never_cache(login_required(view))


# Helpers


def _emotions_by_name(names):
    found = {e.name: e for e in Emotion.objects.filter(name__in=names)}
    return [found[name] for name in names if name in found]


def _saved_check_in(request):
    """The check-in named in ?saved=, for the "Saved" message. Own entries only."""
    pk = request.GET.get("saved", "")
    if not pk.isdecimal():
        return None
    return CheckIn.objects.filter(user=request.user, pk=pk).select_related("emotion").first()


def _redirect(name, **params):
    query = f"?{urlencode(params)}" if params else ""
    return redirect(reverse(f"skills:{name}") + query)


def _filter_groups(request, model, url, fields):
    """Return (filtered queryset, chosen filters, button groups) for a list page."""
    chosen = {}
    for field, _ in fields:
        value = request.GET.get(field)
        if value in dict(model._meta.get_field(field).choices):
            chosen[field] = value

    groups = []
    for field, label in fields:
        others = {k: v for k, v in chosen.items() if k != field}
        counts = dict(model.objects.order_by().values_list(field).annotate(Count("pk")))
        options = [{"label": "All", "query": urlencode(others), "active": field not in chosen}]
        options += [
            {
                "label": text,
                "count": counts[value],
                "query": urlencode({**others, field: value}),
                "active": chosen.get(field) == value,
            }
            for value, text in model._meta.get_field(field).choices
            if value in counts
        ]
        for option in options:
            option["url"] = f"{url}?{option['query']}" if option["query"] else url
        groups.append({"label": label, "options": options})
    return model.objects.filter(**chosen), chosen, groups


def _random_detail(request, model, fields, detail, listing):
    chosen = {f: request.GET[f] for f in fields if request.GET.get(f)}
    item = model.objects.filter(**chosen).order_by("?").first()
    return redirect(f"skills:{detail}", pk=item.pk) if item else _redirect(listing)


def _sources(item):
    return [SOURCE_LABELS.get(key, key) for key in item.sources]


# Today


@page
@require_safe
def today(request):
    pick = todays_pick()
    emotion = pick.emotion
    another = None
    if "another" in request.GET:
        another = Emotion.objects.exclude(pk=pick.emotion_id).order_by("?").first()

    last = local_today()
    first = last - timedelta(days=6)
    by_day = {}
    recent = request.user.check_ins.filter(**during(first, last))
    for entry in recent.select_related("emotion"):  # newest first
        by_day.setdefault(entry.local_date, []).append(entry)
    week = [
        {"date": day, "latest": entries[0] if entries else None, "more": len(entries) - 1}
        for day in (first + timedelta(days=n) for n in range(7))
        for entries in [by_day.get(day, [])]
    ]
    skills = request.user.skills.order_by("id")
    return render(
        request,
        "dj_skills/today.html",
        {
            "section": "today",
            "date": last,
            "emotion": another or emotion,
            "is_another": another is not None,
            "distortion": pick.distortion,
            "quick_emotions": _emotions_by_name(QUICK_EMOTIONS),
            "emotion_count": Emotion.objects.count(),
            "week": week,
            "skills": skills[:5],
            "skill_count": skills.count(),
            "saved": _saved_check_in(request),
        },
    )


# Check in


@page
@require_POST
def quick_check_in(request):
    """Save an emotion with one tap."""
    emotion_id = request.POST.get("emotion", "")
    if not emotion_id.isdecimal():
        raise Http404("No emotion given")
    emotion = get_object_or_404(Emotion, pk=emotion_id)
    with transaction.atomic():
        # Locking the user makes the two requests of a double tap wait in line.
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        now = timezone.now()
        entry = request.user.check_ins.filter(
            emotion=emotion, created_at__gte=now - DOUBLE_TAP
        ).first()
        if entry is None:
            entry = request.user.check_ins.create(emotion=emotion, created_at=now)
    return _redirect("today", saved=entry.pk)


def _options(items, selected):
    return [{"value": i.pk, "label": i.name, "checked": str(i.pk) == str(selected)} for i in items]


def _grouped(items, selected):
    """Options by category. Expects items ordered by category."""
    groups = {}
    for item, option in zip(items, _options(items, selected)):
        groups.setdefault(item.get_category_display(), []).append(option)
    return groups


def _quick_distortions(user, distortions):
    used = Counter(
        user.check_ins.filter(distortion__isnull=False).values_list("distortion_id", flat=True)
    )
    defaults = {name: -n for n, name in enumerate(QUICK_DISTORTIONS)}
    ranked = sorted(
        distortions,
        key=lambda d: (used[d.pk], defaults.get(d.name, -len(defaults))),
        reverse=True,
    )
    return ranked[: len(QUICK_DISTORTIONS)]


@page
def check_in(request, pk=None):
    """Add a check-in, or change one of your own."""
    entry = get_object_or_404(CheckIn, pk=pk, user=request.user) if pk else CheckIn()
    entry.user = request.user
    if request.method == "POST":
        form = CheckInForm(request.POST, instance=entry)
        if form.is_valid():
            return _redirect("history", saved=form.save().pk)
    else:
        # Links such as "I noticed this today" choose a value in advance.
        initial = {f: request.GET[f] for f in ("emotion", "distortion") if f in request.GET}
        form = CheckInForm(instance=entry, initial=initial)

    emotion = form["emotion"].value()
    distortion = form["distortion"].value()
    emotions = list(Emotion.objects.all())
    distortions = list(CognitiveDistortion.objects.all())
    quick_emotions = _emotions_by_name(QUICK_EMOTIONS)
    quick_distortions = _quick_distortions(request.user, distortions)
    more_emotions = _grouped([e for e in emotions if e not in quick_emotions], emotion)
    more_distortions = _grouped([d for d in distortions if d not in quick_distortions], distortion)
    strength = form["strength"].value() or ""
    return render(
        request,
        "dj_skills/check_in.html",
        {
            "section": "check-in",
            "form": form,
            "entry": entry,
            "quick_emotions": _options(quick_emotions, emotion),
            "more_emotions": more_emotions,
            "more_emotions_open": any(
                o["checked"] for group in more_emotions.values() for o in group
            ),
            "emotion_count": len(emotions),
            "strengths": [
                {"value": value, "label": label, "checked": value == strength}
                for value, label in [("", "Skip"), *CheckIn.Strength.choices]
            ],
            "quick_distortions": _options(quick_distortions, distortion),
            "more_distortions": more_distortions,
            "more_distortions_open": any(
                o["checked"] for group in more_distortions.values() for o in group
            ),
            "distortion_count": len(distortions),
            "no_distortion": not distortion,
        },
    )


@page
@require_POST
def delete_check_in(request, pk):
    get_object_or_404(CheckIn, pk=pk, user=request.user).delete()
    return _redirect("today" if request.POST.get("next") == "today" else "history")


# History


def _parse(value, pattern):
    """Parse a date from the address bar; None if it is missing or makes no sense."""
    try:
        parsed = datetime.strptime(value or "", pattern).date()
    except ValueError:
        return None
    return parsed if 2000 <= parsed.year <= 2100 else None


def _bars(entries, field):
    rows = list(
        entries.filter(**{f"{field}__isnull": False})
        .order_by()
        .values_list(f"{field}__name")
        .annotate(total=Count("pk"))
        .order_by("-total", f"{field}__name")[:5]
    )
    return [{"name": n, "total": t, "width": round(100 * t / rows[0][1])} for n, t in rows]


def _month(user, first, today_):
    """Weeks (Sunday first) for a month calendar, with the check-in count per day."""
    weeks = Calendar(firstweekday=6).monthdatescalendar(first.year, first.month)
    created = user.check_ins.filter(**during(weeks[0][0], weeks[-1][-1]))
    counts = Counter(entry.local_date for entry in created)
    return [
        [
            {
                "date": day,
                "in_month": day.month == first.month,
                "is_today": day == today_,
                "count": counts[day],
            }
            for day in week
        ]
        for week in weeks
    ]


@page
@require_safe
def history(request):
    last = local_today()
    day = _parse(request.GET.get("day"), "%Y-%m-%d")
    chosen = request.GET.get("range")
    chosen = None if day else chosen if chosen in RANGES else "30"
    month = _parse(request.GET.get("month"), "%Y-%m") or (day or last).replace(day=1)

    entries = request.user.check_ins.select_related("emotion", "distortion")
    if day:
        entries = entries.filter(**during(day, day))
    elif chosen != "all":
        first = last - timedelta(days=int(chosen) - 1)
        entries = entries.filter(**during(first, last))

    return render(
        request,
        "dj_skills/history.html",
        {
            "section": "history",
            "day": day,
            "chosen": chosen,
            "ranges": RANGES.items(),
            "month": month,
            "previous_month": month - timedelta(days=1),
            "next_month": month + timedelta(days=31),
            "weeks": _month(request.user, month, last),
            "emotions": _bars(entries, "emotion"),
            "distortions": _bars(entries, "distortion"),
            "entries": Paginator(entries, PAGE_SIZE).get_page(request.GET.get("page")),
            "page_query": urlencode({"day": day} if day else {"range": chosen}),
            "has_any": request.user.check_ins.exists(),
            "saved": _saved_check_in(request),
        },
    )


@page
@require_safe
def download(request):
    """All of the user's check-ins as a CSV file."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="check-ins-{local_today().isoformat()}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(["Date", "Time", "Emotion", "Strength", "Thinking trap", "Note"])
    for entry in request.user.check_ins.select_related("emotion", "distortion"):
        writer.writerow(
            [
                entry.local_date.isoformat(),
                entry.local_time.strftime("%H:%M"),
                entry.emotion.name,
                entry.get_strength_display(),
                entry.distortion.name if entry.distortion else "",
                entry.note,
            ]
        )
    return response


# Emotions and distortions


@page
@require_safe
def emotion_list(request):
    items, chosen, groups = _filter_groups(
        request,
        Emotion,
        reverse("skills:emotions"),
        [("valence", "Usually feels"), ("category", "Family")],
    )
    return render(
        request,
        "dj_skills/emotion_list.html",
        {
            "section": "emotions",
            "items": items,
            "groups": groups,
            "total": Emotion.objects.count(),
            "query": urlencode(chosen),
        },
    )


@page
@require_safe
def random_emotion(request):
    return _random_detail(request, Emotion, ["valence", "category"], "emotion", "emotions")


@page
@require_safe
def emotion_detail(request, pk):
    emotion = get_object_or_404(Emotion, pk=pk)
    return render(
        request,
        "dj_skills/emotion_detail.html",
        {
            "section": "emotions",
            "emotion": emotion,
            "family": Emotion.objects.filter(category=emotion.category).exclude(pk=pk),
            "sources": _sources(emotion),
        },
    )


@page
@require_safe
def distortion_list(request):
    items, chosen, groups = _filter_groups(
        request,
        CognitiveDistortion,
        reverse("skills:distortions"),
        [("tier", "How widely listed"), ("category", "Kind")],
    )
    return render(
        request,
        "dj_skills/distortion_list.html",
        {
            "section": "distortions",
            "items": items,
            "groups": groups,
            "total": CognitiveDistortion.objects.count(),
            "query": urlencode(chosen),
        },
    )


@page
@require_safe
def random_distortion(request):
    return _random_detail(
        request, CognitiveDistortion, ["tier", "category"], "distortion", "distortions"
    )


@page
@require_safe
def distortion_detail(request, pk):
    distortion = get_object_or_404(CognitiveDistortion, pk=pk)
    family = CognitiveDistortion.objects.filter(category=distortion.category).exclude(pk=pk)
    return render(
        request,
        "dj_skills/distortion_detail.html",
        {
            "section": "distortions",
            "distortion": distortion,
            "family": family,
            "sources": _sources(distortion),
        },
    )


# My skills


@page
@require_safe
def skill_list(request):
    return render(
        request,
        "dj_skills/skill_list.html",
        {"section": "my-skills", "skills": request.user.skills.order_by("id")},
    )


@page
def skill_form(request, pk=None):
    """Add a skill, or change one of your own."""
    skill = get_object_or_404(Skill, pk=pk, user=request.user) if pk else Skill()
    skill.user = request.user
    form = SkillForm(request.POST or None, instance=skill)
    if request.method == "POST" and form.is_valid():
        form.save()
        return _redirect("my-skills")
    return render(
        request,
        "dj_skills/skill_form.html",
        {"section": "my-skills", "form": form, "skill": skill},
    )


@page
@require_POST
def delete_skill(request, pk):
    get_object_or_404(Skill, pk=pk, user=request.user).delete()
    return _redirect("my-skills")
