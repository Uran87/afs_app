from django.contrib import admin

from .models import Document, DocumentApproval


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("number", "doc_type", "status", "application", "approved_by", "approved_at")
    list_filter = ("doc_type", "status")
    search_fields = ("number", "application__registry_number")
    readonly_fields = ("qr_token", "created_at", "updated_at")


@admin.register(DocumentApproval)
class DocumentApprovalAdmin(admin.ModelAdmin):
    list_display = ("document", "user", "decision", "role_code", "created_at")
    list_filter = ("decision", "role_code")
