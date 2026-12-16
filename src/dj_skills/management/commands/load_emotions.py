"""Load (or refresh) the Emotion reference list from JSON.

    python manage.py load_emotions
    python manage.py load_emotions --dry-run
    python manage.py load_emotions --file /path/to/other.json

Safe to run repeatedly: rows are matched by ``name`` and updated in place,
so it never creates duplicates. Emotions that are in the database but not in
the file are left alone unless ``--prune`` is given.
"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError

from dj_skills.models import Emotion

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "data" / "emotions.json"
FIELDS = ("category", "valence", "description", "typical_triggers", "sources")


class Command(BaseCommand):
    help = "Load the Emotion reference list from a JSON file (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            default=str(DEFAULT_FILE),
            help="JSON file to load (default: the copy shipped with dj-skills).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and report what would change, without saving.",
        )
        parser.add_argument(
            "--prune",
            action="store_true",
            help="Delete emotions that are not in the file.",
        )

    def handle(self, *args, **options):
        path = Path(options["file"])
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise CommandError(f"File not found: {path}")
        except json.JSONDecodeError as exc:
            raise CommandError(f"Invalid JSON in {path}: {exc}")

        rows = data["emotions"] if isinstance(data, dict) else data
        self._validate(rows)

        created = updated = unchanged = 0
        with transaction.atomic():
            for row in rows:
                values = {f: row.get(f, Emotion._meta.get_field(f).get_default()) for f in FIELDS}
                obj = Emotion.objects.filter(name=row["name"]).first()
                if obj is None:
                    Emotion.objects.create(name=row["name"], **values)
                    created += 1
                elif any(getattr(obj, f) != v for f, v in values.items()):
                    for f, v in values.items():
                        setattr(obj, f, v)
                    obj.save()
                    updated += 1
                else:
                    unchanged += 1

            pruned = 0
            if options["prune"]:
                names = [r["name"] for r in rows]
                extra = Emotion.objects.exclude(name__in=names)
                pruned = extra.count()
                try:
                    extra.delete()
                except ProtectedError:
                    raise CommandError(
                        "Cannot prune: some of these emotions are used in check-ins. "
                        "Nothing was changed."
                    )

            if options["dry_run"]:
                transaction.set_rollback(True)

        prefix = "DRY RUN - nothing saved. " if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}{len(rows)} emotions in file: {created} created, "
                f"{updated} updated, {unchanged} unchanged, {pruned} pruned. "
                f"Total in database: {Emotion.objects.count()}."
            )
        )

    def _validate(self, rows):
        categories = set(Emotion.Category.values)
        valences = set(Emotion.Valence.values)
        seen = set()
        errors = []
        for i, row in enumerate(rows, start=1):
            name = row.get("name")
            if not name:
                errors.append(f"row {i}: missing name")
                continue
            if name in seen:
                errors.append(f"row {i}: duplicate name {name!r}")
            seen.add(name)
            if row.get("category") not in categories:
                errors.append(f"{name}: bad category {row.get('category')!r}")
            if row.get("valence") not in valences:
                errors.append(f"{name}: bad valence {row.get('valence')!r}")
        if errors:
            raise CommandError("Invalid emotion data:\n  " + "\n  ".join(errors))
