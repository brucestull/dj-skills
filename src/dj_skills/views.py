from django.db.models import Q
from rest_framework import permissions, viewsets

from .models import Emotion, Skill
from .permissions import IsOwner
from .serializers import EmotionSerializer, SkillSerializer


class SkillViewSet(viewsets.ModelViewSet):
    """CRUD for the authenticated user's own Skills."""

    serializer_class = SkillSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        return Skill.objects.filter(user=self.request.user).order_by("id")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class EmotionViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only list/detail of the shared Emotion reference list.

    Optional query parameters (combine freely):
      ?category=fear        one of the Emotion.Category values
      ?valence=positive     positive | negative | mixed
      ?search=loss          case-insensitive match in name, description or triggers
    Edits happen in the admin or via ``manage.py load_emotions``.
    """

    serializer_class = EmotionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Emotion.objects.all()
        params = self.request.query_params
        if category := params.get("category"):
            qs = qs.filter(category=category)
        if valence := params.get("valence"):
            qs = qs.filter(valence=valence)
        if search := params.get("search"):
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(typical_triggers__icontains=search)
            )
        return qs
