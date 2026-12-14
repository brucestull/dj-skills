from rest_framework import serializers

from .models import Emotion, Skill


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name", "description"]
        read_only_fields = ["id"]


class EmotionSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    valence_display = serializers.CharField(source="get_valence_display", read_only=True)

    class Meta:
        model = Emotion
        fields = [
            "id",
            "name",
            "category",
            "category_display",
            "valence",
            "valence_display",
            "description",
            "typical_triggers",
            "sources",
        ]
        read_only_fields = fields
