from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsApplicant(BasePermission):
    message = "Доступно только заявителю."

    def has_permission(self, request, view) -> bool:
        return bool(request.user.is_authenticated and request.user.role == User.Role.APPLICANT)


class IsOfficer(BasePermission):
    message = "Доступно только офицеру Конторы."

    def has_permission(self, request, view) -> bool:
        return bool(request.user.is_authenticated and request.user.role == User.Role.OFFICER)


class IsChief(BasePermission):
    message = "Доступно только начальнику Конторы."

    def has_permission(self, request, view) -> bool:
        return bool(request.user.is_authenticated and request.user.role == User.Role.CHIEF)


class IsStaffRole(BasePermission):
    """Офицер, начальник, администратор или аудитор."""

    allowed = {
        User.Role.OFFICER,
        User.Role.CHIEF,
        User.Role.ADMIN,
        User.Role.AUDITOR,
    }

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user.is_authenticated
            and (request.user.role in self.allowed or request.user.is_superuser)
        )


class IsChiefOrOfficer(BasePermission):
    allowed = {User.Role.OFFICER, User.Role.CHIEF}

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user.is_authenticated
            and (request.user.role in self.allowed or request.user.is_superuser)
        )
