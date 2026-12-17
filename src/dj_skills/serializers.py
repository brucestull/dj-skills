from rest_framework import serializers

from .models import CognitiveDistortion, Emotion, Skill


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


class CognitiveDistortionSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    valence_display = serializers.CharField(source="get_valence_display", read_only=True)
    tier_display = serializers.CharField(source="get_tier_display", read_only=True)
    related_emotions = serializers.SlugRelatedField(slug_field="name", many=True, read_only=True)

    class Meta:
        model = CognitiveDistortion
        fields = [
            "id",
            "name",
            "also_known_as",
            "category",
            "category_display",
            "valence",
            "valence_display",
            "tier",
            "tier_display",
            "description",
            "example",
            "challenge",
            "related_emotions",
            "sources",
        ]
        read_only_fields = fields
