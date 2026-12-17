"""Emotion of the day: a shuffled deck, saved one date at a time.

The first visit on a new date draws at random from the items not yet shown in
the current round. When every item has been shown, a new round starts. The pick
is saved, so it stays the same all day for everyone.
"""

import random

from django.db.models import Max

from .conf import local_today
from .models import CognitiveDistortion, DailyPick, Emotion


def _draw(field, model):
    """Return (pk, round) for the next item, or None if the list is empty."""
    picks = DailyPick.objects.filter(**{f"{field}__isnull": False})
    current = picks.aggregate(latest=Max(f"{field}_round"))["latest"] or 1
    shown = set(picks.filter(**{f"{field}_round": current}).values_list(f"{field}_id", flat=True))
    everything = set(model.objects.values_list("pk", flat=True))
    left = everything - shown
    if not left:
        current += 1
        # Do not start a new round with the item that ended the last one.
        last = picks.values_list(f"{field}_id", flat=True).first()
        left = everything - {last} or everything
    return (random.choice(sorted(left)), current) if left else None


def todays_pick():
    """Return today's DailyPick, choosing whatever is missing."""
    pick, _ = DailyPick.objects.get_or_create(date=local_today())
    for field, model in (("emotion", Emotion), ("distortion", CognitiveDistortion)):
        if getattr(pick, f"{field}_id") is None and (drawn := _draw(field, model)):
            # Only fill an empty slot: if two first visits overlap, the first one wins.
            DailyPick.objects.filter(pk=pick.pk, **{f"{field}__isnull": True}).update(
                **{f"{field}_id": drawn[0], f"{field}_round": drawn[1]}
            )
    return DailyPick.objects.select_related("emotion", "distortion").get(pk=pick.pk)
