from django.contrib import admin

from .models import Emotion, Skill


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
