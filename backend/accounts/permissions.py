from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import User


def is_club_manager(user):
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_superuser
            or user.role == User.Role.ADMIN
            or (user.username == "coach" and user.role == User.Role.COACH)
        )
    )


class IsClubManager(BasePermission):
    def has_permission(self, request, view):
        return is_club_manager(request.user)


class IsManagerOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or IsClubManager().has_permission(request, view)


class IsCoachOrManager(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or user.role in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH, User.Role.ASSISTANT_COACH})
        )


class IsOwnerOrClubManager(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return request.method in SAFE_METHODS
        if user.is_superuser or user.role in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH}:
            return True
        if user.role == User.Role.ASSISTANT_COACH and hasattr(obj, "coach"):
            return obj.coach.user_id == user.id
        return getattr(obj, "user_id", None) == user.id


