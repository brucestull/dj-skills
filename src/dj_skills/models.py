from django.conf import settings
from django.db import models


class Skill(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="skills",
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Emotion(models.Model):
    """Reference list of emotions (shared by all users, not owned by one).

    Loaded from ``dj_skills/data/emotions.json`` with
    ``python manage.py load_emotions``.
    """

    class Category(models.TextChoices):
        ENJOYMENT = "enjoyment", "Enjoyment"
        ANGER = "anger", "Anger"
        FEAR = "fear", "Fear"
        SADNESS = "sadness", "Sadness"
        DISGUST = "disgust", "Disgust"
        SURPRISE = "surprise", "Surprise"
        SELF_CONSCIOUS = "self_conscious", "Self-conscious"
        SOCIAL = "social", "Social"
        INTEREST_WONDER = "interest_wonder", "Interest & wonder"
        DESIRE = "desire", "Desire"

    class Valence(models.TextChoices):
        POSITIVE = "positive", "Positive"
        NEGATIVE = "negative", "Negative"
        MIXED = "mixed", "Mixed"

    name = models.CharField(max_length=60, unique=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    valence = models.CharField(max_length=10, choices=Valence.choices)
    description = models.TextField(blank=True)
    typical_triggers = models.TextField(
        "when it usually happens",
        blank=True,
        help_text="Events and situations that commonly bring this emotion on.",
    )
    sources = models.JSONField(
        default=list,
        blank=True,
        help_text="Research taxonomies that list this emotion.",
    )

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class CognitiveDistortion(models.Model):
    """Reference list of cognitive distortions (shared by all users).

    Loaded from ``dj_skills/data/cognitive_distortions.json`` with
    ``python manage.py load_cognitive_distortions``.

    This is educational reference data, not a diagnostic tool.
    """

    class Category(models.TextChoices):
        EXTREMES = "extremes", "Thinking in extremes"
        FILTERING = "filtering", "Filtering the evidence"
        ASSUMPTIONS = "assumptions", "Assuming and predicting"
        RULES_JUDGMENTS = "rules_judgments", "Rules and judgments"
        RESPONSIBILITY_CONTROL = "responsibility_control", "Responsibility and control"

    class Valence(models.TextChoices):
        NEGATIVE = "negative", "Negative"
        POSITIVE = "positive", "Positive"
        MIXED = "mixed", "Mixed"

    class Tier(models.TextChoices):
        CORE = "core", "Core"
        EXTENDED = "extended", "Extended"
        POPULAR = "popular", "Popular"

    name = models.CharField(max_length=80, unique=True)
    also_known_as = models.CharField(
        max_length=200,
        blank=True,
        help_text="Other names for the same distortion, separated by commas.",
    )
    category = models.CharField(max_length=30, choices=Category.choices)
    valence = models.CharField(
        max_length=10,
        choices=Valence.choices,
        default=Valence.NEGATIVE,
        help_text=(
            "Which way the thought usually bends reality: worse than it is "
            "(negative), better than it is (positive), or either way (mixed)."
        ),
    )
    tier = models.CharField(
        max_length=10,
        choices=Tier.choices,
        help_text=(
            "How widely it is listed: core = at least 3 of the 5 clinical lists, "
            "extended = 1 or 2 of them, popular = self-help lists only."
        ),
    )
    description = models.TextField()
    example = models.TextField(
        "example thought",
        blank=True,
        help_text="What this distortion sounds like as a thought.",
    )
    challenge = models.TextField(
        "question to ask yourself",
        blank=True,
        help_text="A question that helps check the thought against the facts.",
    )
    sources = models.JSONField(
        default=list,
        blank=True,
        help_text="Published lists that include this distortion.",
    )

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name
