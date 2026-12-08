from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Operator, Organization, User


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "unp", "address")
    search_fields = ("name", "unp")


@admin.register(Operator)
class OperatorAdmin(admin.ModelAdmin):
    list_display = ("full_name", "phone", "organization", "user")
    list_filter = ("organization",)
    search_fields = ("full_name", "phone")


@admin.register(User)
class AFSUserAdmin(UserAdmin):
    list_display = ("username", "full_name", "role", "organization", "is_active")
    list_filter = ("role", "organization", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        (
            "АФС",
            {
                "fields": (
                    "full_name",
                    "phone",
                    "role",
                    "organization",
                    "must_change_password",
                )
            },
        ),
    )
