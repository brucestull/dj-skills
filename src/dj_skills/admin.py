from django.contrib import admin

from .models import CognitiveDistortion, DailyPick, Emotion, Skill


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "description")
    list_filter = ("user",)
    search_fields = ("name", "description")


@admin.register(Emotion)
class EmotionAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "valence")
    list_filter = ("category", "valence")
    search_fields = ("name", "description", "typical_triggers")


@admin.register(CognitiveDistortion)
class CognitiveDistortionAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "valence", "tier")
    list_filter = ("category", "valence", "tier")
    search_fields = ("name", "also_known_as", "description", "example")
    filter_horizontal = ("related_emotions",)


@admin.register(DailyPick)
class DailyPickAdmin(admin.ModelAdmin):
    list_display = ("date", "emotion", "distortion")
    list_select_related = ("emotion", "distortion")
    date_hierarchy = "date"
    autocomplete_fields = ("emotion", "distortion")


# CheckIn is left out on purpose: entries are private to the person who wrote them.
