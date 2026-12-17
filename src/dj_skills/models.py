from django.conf import settings
from django.db import models
from django.utils import timezone

from .conf import local_datetime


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
    related_emotions = models.ManyToManyField(
        Emotion,
        blank=True,
        related_name="related_distortions",
        verbose_name="often comes with",
        help_text="Emotions that commonly go with this distortion.",
    )

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class CheckIn(models.Model):
    """One private "how I feel" entry. Only its owner sees it in the app.

    Deliberately not registered in the admin, and ``__str__`` shows no content,
    because the admin prints it when a delete is blocked or cascades.
    """

    class Strength(models.TextChoices):
        LIGHT = "light", "Light"
        MEDIUM = "medium", "Medium"
        STRONG = "strong", "Strong"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="check_ins",
    )
    # PROTECT: pruning the reference lists must never delete someone's entries.
    emotion = models.ForeignKey(Emotion, on_delete=models.PROTECT, related_name="check_ins")
    strength = models.CharField(max_length=10, choices=Strength.choices, blank=True)
    distortion = models.ForeignKey(
        CognitiveDistortion,
        on_delete=models.PROTECT,
        related_name="check_ins",
        null=True,
        blank=True,
        verbose_name="thinking trap",
    )
    note = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "-created_at"], name="dj_skills_checkin_user")]

    def __str__(self):
        return f"Check-in {self.pk}"

    @property
    def local_date(self):
        return local_datetime(self.created_at).date()

    @property
    def local_time(self):
        return local_datetime(self.created_at).time()


class DailyPick(models.Model):
    """The emotion of the day and the thinking trap to notice, one row per date.

    Filled in by ``dj_skills.daily.todays_pick``. The round numbers record which
    pass through the list a pick belongs to, so nothing repeats within a round.
    """

    date = models.DateField(unique=True)
    emotion = models.ForeignKey(
        Emotion, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    emotion_round = models.PositiveIntegerField(default=0, editable=False)
    distortion = models.ForeignKey(
        CognitiveDistortion, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    distortion_round = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"Daily pick for {self.date}"
