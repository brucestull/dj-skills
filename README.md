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

## Cognitive distortions (v0.5.0)

A `CognitiveDistortion` reference model shared by all users. This is educational
reference data, not a diagnostic tool.

| Field | Meaning |
| --- | --- |
| `name` | Unique name, e.g. "Mind reading" |
| `also_known_as` | Other names for it, separated by commas |
| `category` | extremes, filtering, assumptions, rules_judgments, responsibility_control |
| `valence` | Which way the thought bends reality: `negative` (worse than it is), `positive` (better than it is) or `mixed` (either way) |
| `tier` | How widely it is listed: `core` (at least 3 of the 5 clinical lists), `extended` (1 or 2), `popular` (self-help list only) |
| `description` | Plain-language description |
| `example` | What it sounds like as a thought |
| `challenge` | A question that helps check the thought |
| `related_emotions` | Emotions that commonly go with it (links to `Emotion`) |
| `sources` | Which published lists include it (JSON list) |

There is no single official list. The package ships 25 distortions in
`dj_skills/data/cognitive_distortions.json`: the union of five clinical lists
(Beck 1963/1979, Burns 1980/1989, Judith Beck 2011, the CD-Quest questionnaire
2015, Leahy) and the self-help list most websites reuse (McKay, Davis & Fanning
1981). 14 are core, 6 extended and 5 popular. Descriptions, examples and
questions are written for this project; categories, valence and related emotions are
project choices.
No shipped entry is `positive`; that value is there for entries you add.

```
python manage.py migrate
python manage.py load_emotions
python manage.py load_cognitive_distortions
```

Options are the same as `load_emotions`: `--dry-run`, `--file PATH`, `--prune`.

API (read-only, login required), with the app mounted at `api/`:

| Method | Path | What |
| --- | --- | --- |
| GET | `/api/cognitive-distortions/` | All distortions (ordered by category, then name) |
| GET | `/api/cognitive-distortions/<id>/` | One distortion |

Filters (combine freely): `?category=filtering`, `?valence=negative|positive|mixed`,
`?tier=core|extended|popular`, `?search=should` (name, other names, description or
example). Each item includes `category_display`, `valence_display` and `tier_display`.

## Pages (v0.6.0)

Server-rendered pages with their own templates and stylesheet: no build step and no
JavaScript. Mount them apart from the API:

```python
urlpatterns = [
    path("api/", include("dj_skills.urls")),
    path("skills/", include("dj_skills.web_urls")),
]
```

| Path under `skills/` | What |
| --- | --- |
| (root) | Today: emotion of the day, one-tap check-in, a thinking trap to notice, last 7 days, your skills |
| `check-in/` | Emotion, then optional strength, thinking trap and note |
| `history/` | Calendar, counts and entries; CSV download |
| `emotions/`, `distortions/` | The reference lists with filters, and a page for each item |
| `my-skills/` | Add, change and delete your own skills |

Settings:

- `DJ_SKILLS_TIME_ZONE`, e.g. `"America/New_York"`: when a new day starts and which times
  are shown. Falls back to `TIME_ZONE`.
- `LOGIN_URL`: every page needs a login.

Also needed: `USE_TZ = True` (Django's default), `django.contrib.staticfiles`, and the
`request` context processor. To change the look, add your own
`templates/dj_skills/base.html` to the project.

**Emotion of the day** (`DailyPick`): the first visit of the day draws at random from the
emotions not yet shown in this round and saves the choice, so it is the same all day for
everyone, and nothing repeats until the whole list has been shown. The thinking trap works
the same way. Either can be changed in the admin.

**Check-ins are private** (`CheckIn`): each person sees only their own, and the model is
left out of the admin on purpose. They are stored as plain text, so whoever can read the
database can read them. Serve the pages over HTTPS. Emotions and distortions used in a
check-in cannot be pruned or deleted.

## Tests

```
uv run coverage run -m django test --settings=tests.settings
uv run coverage report
```

The report fails if line or branch coverage drops below 100%.
