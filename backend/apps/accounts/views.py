from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.audit import log_event

from .models import Aircraft, Operator, Organization, User
from .permissions import IsAdminRole
from .serializers import (
    AdminOrganizationSerializer,
    AdminPasswordResetSerializer,
    AdminUserCreateSerializer,
    AdminUserSerializer,
    AdminUserUpdateSerializer,
    AircraftSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    OperatorSerializer,
    UserSerializer,
)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        return Response({"detail": "CSRF cookie set"})


class LoginView(APIView):
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    @extend_schema(request=LoginSerializer, responses={200: UserSerializer})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        candidate = User.objects.filter(
            username=serializer.validated_data["username"],
        ).first()
        if candidate is not None and not candidate.is_active:
            log_event(
                request,
                "auth.login.blocked",
                details={"username": candidate.username},
            )
            return Response(
                {"detail": "Пользователь заблокирован."},
                status=status.HTTP_403_FORBIDDEN,
            )
        user = authenticate(
            request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            log_event(
                request,
                "auth.login.failed",
                details={"username": serializer.validated_data["username"]},
            )
            return Response(
                {"detail": "Неверный логин или пароль."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not user.is_active:
            return Response(
                {"detail": "Пользователь заблокирован."},
                status=status.HTTP_403_FORBIDDEN,
            )
        login(request, user)
        log_event(request, "auth.login", entity_type="user", entity_id=user.pk)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        log_event(request, "auth.logout", entity_type="user", entity_id=request.user.pk)
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    @extend_schema(responses={200: UserSerializer})
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=UserSerializer, responses={200: UserSerializer})
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(
            request,
            "profile.updated",
            entity_type="user",
            entity_id=request.user.pk,
        )
        return Response(serializer.data)


class AdminUserListView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminUserSerializer

    @extend_schema(responses={200: AdminUserSerializer(many=True)})
    def get(self, request):
        ordering = request.query_params.get("ordering", "-date")
        queryset = User.objects.select_related("organization")
        search = request.query_params.get("q", "").strip()
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search)
                | Q(full_name__icontains=search)
                | Q(email__icontains=search)
            )
        role_filter = request.query_params.get("role")
        if role_filter:
            queryset = queryset.filter(role=role_filter)
        is_active = request.query_params.get("is_active")
        if is_active in {"0", "1"}:
            queryset = queryset.filter(is_active=is_active == "1")
        if ordering == "name":
            queryset = queryset.order_by("full_name", "username")
        elif ordering == "-name":
            queryset = queryset.order_by("-full_name", "-username")
        elif ordering == "status":
            queryset = queryset.order_by("-is_active", "username")
        elif ordering == "-status":
            queryset = queryset.order_by("is_active", "username")
        elif ordering == "date":
            queryset = queryset.order_by("date_joined", "id")
        else:
            queryset = queryset.order_by("-date_joined", "-id")

        return Response(AdminUserSerializer(queryset, many=True).data)

    @extend_schema(
        request=AdminUserCreateSerializer,
        responses={201: AdminUserSerializer},
    )
    def post(self, request):
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_event(
            request,
            "user.created",
            entity_type="user",
            entity_id=user.pk,
        )
        return Response(
            AdminUserSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class AdminUserDetailView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminUserSerializer

    def get_object(self, pk: int) -> User:
        return get_object_or_404(User.objects.select_related("organization"), pk=pk)

    @extend_schema(responses={200: AdminUserSerializer})
    def get(self, request, pk: int):
        return Response(AdminUserSerializer(self.get_object(pk)).data)

    @extend_schema(
        request=AdminUserUpdateSerializer,
        responses={200: AdminUserSerializer},
    )
    def patch(self, request, pk: int):
        user = self.get_object(pk)
        if user.is_superuser and not request.user.is_superuser:
            return Response(
                {"detail": "Редактировать суперпользователя может только суперпользователь."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if user.pk == request.user.pk:
            if request.data.get("is_active") is False:
                return Response(
                    {"detail": "Нельзя заблокировать собственную учётную запись."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if "role" in request.data and request.data.get("role") != User.Role.ADMIN:
                return Response(
                    {"detail": "Нельзя изменить собственную роль администратора."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer = AdminUserUpdateSerializer(
            user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_event(
            request,
            "user.updated",
            entity_type="user",
            entity_id=user.pk,
        )
        return Response(AdminUserSerializer(user).data)


class AdminPasswordResetView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminPasswordResetSerializer

    @extend_schema(
        request=AdminPasswordResetSerializer,
        responses={200: AdminUserSerializer},
    )
    def post(self, request, pk: int):
        user = get_object_or_404(User.objects.select_related("organization"), pk=pk)
        if user.is_superuser and not request.user.is_superuser:
            return Response(
                {"detail": "Сбросить пароль суперпользователя может только суперпользователь."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = AdminPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = serializer.validated_data[
            "must_change_password"
        ]
        user.save(update_fields=["password", "must_change_password"])
        log_event(
            request,
            "user.password.reset",
            entity_type="user",
            entity_id=user.pk,
        )
        return Response(AdminUserSerializer(user).data)


def _can_manage_operators(user) -> bool:
    return user.role in {User.Role.APPLICANT, User.Role.ADMIN} or user.is_superuser


class OperatorListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OperatorSerializer

    @extend_schema(responses={200: OperatorSerializer(many=True)})
    def get(self, request):
        if not _can_manage_operators(request.user):
            return Response(
                {"detail": "Список операторов доступен заявителю и администратору."},
                status=status.HTTP_403_FORBIDDEN,
            )
        queryset = Operator.objects.select_related("organization", "user")
        if request.user.role == User.Role.ADMIN or request.user.is_superuser:
            organization_id = request.query_params.get("organization")
            if organization_id:
                queryset = queryset.filter(organization_id=organization_id)
        else:
            if not request.user.organization_id:
                return Response(
                    {"detail": "У пользователя не указана организация."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(organization_id=request.user.organization_id)
        return Response(OperatorSerializer(queryset, many=True).data)

    @extend_schema(request=OperatorSerializer, responses={201: OperatorSerializer})
    def post(self, request):
        if not _can_manage_operators(request.user):
            return Response(
                {"detail": "Добавлять операторов может заявитель или администратор."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = OperatorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link_to_me = serializer.validated_data.pop("link_to_me", False)
        organization = serializer.validated_data.get("organization")
        if request.user.role == User.Role.ADMIN or request.user.is_superuser:
            if not organization:
                return Response(
                    {"organization": ["Укажите организацию."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if not request.user.organization_id:
                return Response(
                    {"detail": "У пользователя не указана организация."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            organization = request.user.organization

        if link_to_me and Operator.objects.filter(user=request.user).exists():
            return Response(
                {"link_to_me": ["Учётная запись уже связана с другим оператором."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        operator = serializer.save(organization=organization)
        if link_to_me:
            operator.user = request.user
            operator.save(update_fields=["user"])
        log_event(
            request,
            "operator.created",
            entity_type="operator",
            entity_id=operator.pk,
        )
        return Response(
            OperatorSerializer(operator).data,
            status=status.HTTP_201_CREATED,
        )


class OperatorDetailView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OperatorSerializer

    def get_object(self, request, pk: int) -> Operator:
        if not _can_manage_operators(request.user):
            return None
        queryset = Operator.objects.select_related("organization", "user")
        if request.user.role != User.Role.ADMIN and not request.user.is_superuser:
            queryset = queryset.filter(organization_id=request.user.organization_id)
        return get_object_or_404(queryset, pk=pk)

    @extend_schema(responses={200: OperatorSerializer})
    def get(self, request, pk: int):
        operator = self.get_object(request, pk)
        if operator is None:
            return Response(
                {"detail": "Нет доступа."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(OperatorSerializer(operator).data)

    @extend_schema(request=OperatorSerializer, responses={200: OperatorSerializer})
    def patch(self, request, pk: int):
        operator = self.get_object(request, pk)
        if operator is None:
            return Response(
                {"detail": "Нет доступа."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = OperatorSerializer(operator, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        link_to_me = serializer.validated_data.pop("link_to_me", None)
        if request.user.role != User.Role.ADMIN and not request.user.is_superuser:
            serializer.validated_data.pop("organization", None)
            serializer.save(organization=request.user.organization)
        else:
            serializer.save()

        if link_to_me is True and operator.user_id != request.user.pk:
            if Operator.objects.filter(user=request.user).exclude(pk=operator.pk).exists():
                return Response(
                    {"link_to_me": ["Учётная запись уже связана с другим оператором."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            operator.user = request.user
            operator.save(update_fields=["user"])
        elif link_to_me is False and operator.user_id == request.user.pk:
            operator.user = None
            operator.save(update_fields=["user"])

        log_event(
            request,
            "operator.updated",
            entity_type="operator",
            entity_id=operator.pk,
        )
        return Response(OperatorSerializer(operator).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        operator = self.get_object(request, pk)
        if operator is None:
            return Response(
                {"detail": "Нет доступа."},
                status=status.HTTP_403_FORBIDDEN,
            )
        operator_id = operator.pk
        operator.delete()
        log_event(
            request,
            "operator.deleted",
            entity_type="operator",
            entity_id=operator_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


def _can_manage_aircraft(user) -> bool:
    return user.role in {User.Role.APPLICANT, User.Role.ADMIN} or user.is_superuser


class AircraftListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AircraftSerializer

    @extend_schema(responses={200: AircraftSerializer(many=True)})
    def get(self, request):
        if not _can_manage_aircraft(request.user):
            return Response(
                {"detail": "Авиапарк доступен заявителю и администратору."},
                status=status.HTTP_403_FORBIDDEN,
            )
        queryset = Aircraft.objects.select_related("organization")
        if request.user.role == User.Role.ADMIN or request.user.is_superuser:
            organization_id = request.query_params.get("organization")
            if organization_id:
                queryset = queryset.filter(organization_id=organization_id)
        else:
            if not request.user.organization_id:
                return Response(
                    {"detail": "У пользователя не указана организация."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(organization_id=request.user.organization_id)
        return Response(AircraftSerializer(queryset, many=True).data)

    @extend_schema(request=AircraftSerializer, responses={201: AircraftSerializer})
    def post(self, request):
        if not _can_manage_aircraft(request.user):
            return Response(
                {"detail": "Добавлять БЛА может заявитель или администратор."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = AircraftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = serializer.validated_data.get("organization")
        if request.user.role == User.Role.ADMIN or request.user.is_superuser:
            if not organization:
                return Response(
                    {"organization": ["Укажите организацию."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            if not request.user.organization_id:
                return Response(
                    {"detail": "У пользователя не указана организация."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            organization = request.user.organization
        aircraft = serializer.save(organization=organization)
        log_event(
            request,
            "aircraft.created",
            entity_type="aircraft",
            entity_id=aircraft.pk,
        )
        return Response(
            AircraftSerializer(aircraft).data,
            status=status.HTTP_201_CREATED,
        )


class AircraftDetailView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AircraftSerializer

    def get_object(self, request, pk: int) -> Aircraft:
        if not _can_manage_aircraft(request.user):
            return None
        queryset = Aircraft.objects.select_related("organization")
        if request.user.role != User.Role.ADMIN and not request.user.is_superuser:
            queryset = queryset.filter(organization_id=request.user.organization_id)
        return get_object_or_404(queryset, pk=pk)

    @extend_schema(responses={200: AircraftSerializer})
    def get(self, request, pk: int):
        aircraft = self.get_object(request, pk)
        if aircraft is None:
            return Response(
                {"detail": "Нет доступа."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(AircraftSerializer(aircraft).data)

    @extend_schema(request=AircraftSerializer, responses={200: AircraftSerializer})
    def patch(self, request, pk: int):
        aircraft = self.get_object(request, pk)
        if aircraft is None:
            return Response(
                {"detail": "Нет доступа."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = AircraftSerializer(aircraft, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if request.user.role != User.Role.ADMIN and not request.user.is_superuser:
            serializer.validated_data.pop("organization", None)
            serializer.save(organization=request.user.organization)
        else:
            serializer.save()
        log_event(
            request,
            "aircraft.updated",
            entity_type="aircraft",
            entity_id=aircraft.pk,
        )
        return Response(AircraftSerializer(aircraft).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        aircraft = self.get_object(request, pk)
        if aircraft is None:
            return Response(
                {"detail": "Нет доступа."},
                status=status.HTTP_403_FORBIDDEN,
            )
        aircraft_id = aircraft.pk
        aircraft.delete()
        log_event(
            request,
            "aircraft.deleted",
            entity_type="aircraft",
            entity_id=aircraft_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminOrganizationListCreateView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminOrganizationSerializer

    def get_queryset(self):
        return Organization.objects.annotate(
            users_count=Count("users", distinct=True),
            operators_count=Count("operators", distinct=True),
            applications_count=Count("applications", distinct=True),
        )

    @extend_schema(responses={200: AdminOrganizationSerializer(many=True)})
    def get(self, request):
        ordering = request.query_params.get("ordering", "name")
        ordering_map = {
            "name": ("name", "id"),
            "-name": ("-name", "-id"),
            "date": ("created_at", "id"),
            "-date": ("-created_at", "-id"),
        }
        queryset = self.get_queryset().order_by(
            *ordering_map.get(ordering, ordering_map["name"])
        )
        return Response(AdminOrganizationSerializer(queryset, many=True).data)

    @extend_schema(
        request=AdminOrganizationSerializer,
        responses={201: AdminOrganizationSerializer},
    )
    def post(self, request):
        serializer = AdminOrganizationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = serializer.save()
        log_event(
            request,
            "organization.created",
            entity_type="organization",
            entity_id=organization.pk,
        )
        return Response(
            AdminOrganizationSerializer(
                self.get_queryset().get(pk=organization.pk)
            ).data,
            status=status.HTTP_201_CREATED,
        )


class AdminOrganizationDetailView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminOrganizationSerializer

    def get_queryset(self):
        return Organization.objects.annotate(
            users_count=Count("users", distinct=True),
            operators_count=Count("operators", distinct=True),
            applications_count=Count("applications", distinct=True),
        )

    @extend_schema(responses={200: AdminOrganizationSerializer})
    def get(self, request, pk: int):
        organization = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(AdminOrganizationSerializer(organization).data)

    @extend_schema(
        request=AdminOrganizationSerializer,
        responses={200: AdminOrganizationSerializer},
    )
    def patch(self, request, pk: int):
        organization = get_object_or_404(Organization, pk=pk)
        serializer = AdminOrganizationSerializer(
            organization,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(
            request,
            "organization.updated",
            entity_type="organization",
            entity_id=organization.pk,
        )
        return Response(
            AdminOrganizationSerializer(
                self.get_queryset().get(pk=organization.pk)
            ).data
        )

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        organization = get_object_or_404(Organization, pk=pk)
        organization_id = organization.pk
        if organization.users.exists() or organization.applications.exists():
            return Response(
                {
                    "detail": (
                        "Нельзя удалить организацию: к ней привязаны пользователи "
                        "или заявки."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            organization.delete()
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "Нельзя удалить организацию: к ней привязаны пользователи "
                        "или заявки."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        log_event(
            request,
            "organization.deleted",
            entity_type="organization",
            entity_id=organization_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    @extend_schema(request=ChangePasswordSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["old_password"]):
            return Response(
                {"detail": "Старый пароль неверен."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        update_session_auth_hash(request, user)
        log_event(request, "auth.password.changed", entity_type="user", entity_id=user.pk)
        return Response({"detail": "Пароль изменён."})
