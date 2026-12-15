"""Load (or refresh) the CognitiveDistortion reference list from JSON.

    python manage.py load_cognitive_distortions
    python manage.py load_cognitive_distortions --dry-run
    python manage.py load_cognitive_distortions --file /path/to/other.json

Safe to run repeatedly: rows are matched by ``name`` and updated in place,
so it never creates duplicates. Distortions that are in the database but not
in the file are left alone unless ``--prune`` is given.
"""

import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from dj_skills.models import CognitiveDistortion

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "data" / "cognitive_distortions.json"
FIELDS = (
    "also_known_as",
    "category",
    "valence",
    "tier",
    "description",
    "example",
    "challenge",
    "sources",
)


class Command(BaseCommand):
    help = "Load the CognitiveDistortion reference list from a JSON file (idempotent)."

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
            help="Delete distortions that are not in the file.",
        )

    def handle(self, *args, **options):
        rows = self._validate(self._read(Path(options["file"])))

        created = updated = unchanged = pruned = 0
        with transaction.atomic():
            for name, values in rows.items():
                obj = CognitiveDistortion.objects.filter(name=name).first()
                if obj is None:
                    CognitiveDistortion.objects.create(name=name, **values)
                    created += 1
                elif any(getattr(obj, f) != v for f, v in values.items()):
                    for f, v in values.items():
                        setattr(obj, f, v)
                    obj.save()
                    updated += 1
                else:
                    unchanged += 1

            if options["prune"]:
                pruned, _ = CognitiveDistortion.objects.exclude(name__in=rows).delete()

            if options["dry_run"]:
                transaction.set_rollback(True)

        prefix = "DRY RUN - nothing saved. " if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}{len(rows)} cognitive distortions in file: {created} created, "
                f"{updated} updated, {unchanged} unchanged, {pruned} pruned. "
                f"Total in database: {CognitiveDistortion.objects.count()}."
            )
        )

    def _read(self, path):
        """Return the list of rows: a bare JSON list, or {"distortions": [...]}."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise CommandError(f"File not found: {path}")
        except json.JSONDecodeError as exc:
            raise CommandError(f"Invalid JSON in {path}: {exc}")

        rows = data.get("distortions") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not rows:
            raise CommandError(f"No cognitive distortions found in {path}")
        return rows

    def _validate(self, rows):
        """Check every row against the model; return {name: field values}."""
        valid = {}
        errors = []
        for i, row in enumerate(rows, start=1):
            if not isinstance(row, dict) or not row.get("name"):
                errors.append(f"row {i}: missing name")
                continue
            name = row["name"]
            if name in valid:
                errors.append(f"row {i}: duplicate name {name!r}")
                continue
            values = {
                f: row.get(f, CognitiveDistortion._meta.get_field(f).get_default()) for f in FIELDS
            }
            valid[name] = values
            try:
                # Choices, required fields and max lengths, as the model defines them.
                CognitiveDistortion(name=name, **values).clean_fields()
            except ValidationError as exc:
                for field, messages in exc.message_dict.items():
                    errors.append(f"{name}: {field}: {' '.join(messages)}")
        if errors:
            raise CommandError("Invalid cognitive distortion data:\n  " + "\n  ".join(errors))
        return valid
