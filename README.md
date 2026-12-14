# dj-skills

A tiny reusable Django app. It provides one model, `Skill`, where each skill
belongs to a user — so a user can have many skills.

## Install (from GitHub, pinned to a tag)

```
uv add "git+https://github.com/brucestull/dj-skills.git@v0.1.0"
```

## Enable it

Add the app to `INSTALLED_APPS` (note the underscore — the import name is
`dj_skills`, not `dj-skills`):

```python
INSTALLED_APPS = [
    # ...
    "dj_skills",
]
```

Then run migrations:

```
python manage.py migrate
```

## What you get

- A `Skill` model: `name`, `description`, and a `user` foreign key
  (`settings.AUTH_USER_MODEL`, `related_name="skills"`).
- `Skill` registered in the Django admin.

## The model

```python
class Skill(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="skills",
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
```

Access a user's skills with `user.skills.all()`.

## Emotions (v0.3.0)

An `Emotion` reference model shared by all users (not per-user like `Skill`):

| Field | Meaning |
| --- | --- |
| `name` | Unique emotion name, e.g. "Relief" |
| `category` | Family: enjoyment, anger, fear, sadness, disgust, surprise, self_conscious, social, interest_wonder, desire |
| `valence` | `positive`, `negative` or `mixed` (how it usually feels, not whether it is "good") |
| `description` | Plain-language description |
| `typical_triggers` | When it usually happens: common events and situations |
| `sources` | Which research taxonomies list it (JSON list) |

The package ships 43 emotions in `dj_skills/data/emotions.json`: the union of
Cowen & Keltner (2017, 27 categories), the Geneva Emotion Wheel (20 families),
Lazarus (1991, 15 emotions) plus Ekman's universal emotions and Fredrickson's
ten positive emotions. Descriptions are written for this project.

Load or refresh them (safe to re-run; matches on `name`):

```
python manage.py migrate
python manage.py load_emotions
```

Options: `--dry-run` (validate and report only), `--file PATH` (load another
JSON file with the same shape), `--prune` (delete emotions not in the file).

## Emotions REST API (v0.4.0)

Read-only, login required (same auth as the Skill API). With the app mounted at
`api/`:

| Method | Path | What |
| --- | --- | --- |
| GET | `/api/emotions/` | All emotions (ordered by category, then name) |
| GET | `/api/emotions/<id>/` | One emotion |

Filters (combine freely): `?category=fear`, `?valence=positive|negative|mixed`,
`?search=loss` (name, description or triggers). Each item includes `category_display`
and `valence_display` labels. Emotions are edited in the admin or reloaded with
`load_emotions`; the API does not allow writes.
