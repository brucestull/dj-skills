from rest_framework import permissions


class IsOwner(permissions.BasePermission):
    """Object-level permission: only a skill's owner may view or change it."""

    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.id
