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
