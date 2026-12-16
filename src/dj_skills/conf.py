"""Settings and local-time helpers.

``DJ_SKILLS_TIME_ZONE`` decides when a new day starts and which times are shown,
e.g. "America/New_York". It falls back to the project's ``TIME_ZONE``.
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


def local_tz():
    return ZoneInfo(getattr(settings, "DJ_SKILLS_TIME_ZONE", None) or settings.TIME_ZONE)


def local_datetime(value):
    return value.astimezone(local_tz())


def local_today():
    return local_datetime(timezone.now()).date()


def during(first, last):
    """Filter arguments for ``created_at`` from the start of ``first`` to the end of ``last``."""
    tz = local_tz()
    return {
        "created_at__gte": datetime.combine(first, time.min, tzinfo=tz),
        "created_at__lt": datetime.combine(last + timedelta(days=1), time.min, tzinfo=tz),
    }
