from rest_framework import permissions, viewsets

from .models import Skill
from .permissions import IsOwner
from .serializers import SkillSerializer


class SkillViewSet(viewsets.ModelViewSet):
    """CRUD for the authenticated user's own Skills."""

    serializer_class = SkillSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        return Skill.objects.filter(user=self.request.user).order_by("id")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
