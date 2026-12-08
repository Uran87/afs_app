from rest_framework import serializers

from .models import Aircraft, Operator, Organization, User


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["id", "name", "unp", "address"]


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    display_name = serializers.CharField(read_only=True)
    is_operator = serializers.BooleanField(read_only=True)
    organization_name = serializers.CharField(
        source="organization.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "full_name",
            "display_name",
            "email",
            "phone",
            "role",
            "role_display",
            "organization",
            "organization_name",
            "is_operator",
            "must_change_password",
        ]
        read_only_fields = [
            "id",
            "username",
            "role",
            "organization",
            "organization_name",
            "is_operator",
            "must_change_password",
        ]


class AircraftSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all(),
        required=False,
    )
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = Aircraft
        fields = [
            "id",
            "organization",
            "organization_name",
            "aircraft_type",
            "registration_number",
            "serial_number",
            "created_at",
        ]
        read_only_fields = ["id", "organization_name", "created_at"]


class OperatorSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all(),
        required=False,
    )
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    linked_user_name = serializers.CharField(
        source="user.display_name",
        read_only=True,
        allow_null=True,
    )
    link_to_me = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = Operator
        fields = [
            "id",
            "organization",
            "organization_name",
            "full_name",
            "phone",
            "user",
            "linked_user_name",
            "link_to_me",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "organization_name",
            "user",
            "linked_user_name",
            "created_at",
        ]

    def validate(self, attrs):
        phone = attrs.get("phone", getattr(self.instance, "phone", ""))
        if not str(phone or "").strip():
            raise serializers.ValidationError(
                {"phone": "Укажите телефон оператора БЛА."}
            )
        return attrs


class AdminOrganizationSerializer(serializers.ModelSerializer):
    users_count = serializers.IntegerField(read_only=True)
    operators_count = serializers.IntegerField(read_only=True)
    applications_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "unp",
            "address",
            "users_count",
            "operators_count",
            "applications_count",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "users_count",
            "operators_count",
            "applications_count",
            "created_at",
        ]


class AdminUserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    display_name = serializers.CharField(read_only=True)
    organization_name = serializers.CharField(
        source="organization.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "full_name",
            "display_name",
            "email",
            "phone",
            "role",
            "role_display",
            "organization",
            "organization_name",
            "is_active",
            "is_staff",
            "must_change_password",
            "date_joined",
            "last_login",
        ]
        read_only_fields = fields


class AdminUserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        trim_whitespace=False,
    )

    class Meta:
        model = User
        fields = [
            "username",
            "password",
            "full_name",
            "email",
            "phone",
            "role",
            "organization",
            "is_active",
            "must_change_password",
        ]

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.is_staff = user.role == User.Role.ADMIN
        user.set_password(password)
        user.save()
        return user


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "full_name",
            "email",
            "phone",
            "role",
            "organization",
            "is_active",
            "must_change_password",
        ]

    def update(self, instance, validated_data):
        user = super().update(instance, validated_data)
        user.is_staff = user.role == User.Role.ADMIN or user.is_superuser
        user.save(update_fields=["is_staff"])
        return user


class AdminPasswordResetSerializer(serializers.Serializer):
    new_password = serializers.CharField(
        min_length=8,
        trim_whitespace=False,
    )
    must_change_password = serializers.BooleanField(default=True)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False, min_length=8)
