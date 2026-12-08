from rest_framework import serializers

from .models import Document, DocumentApproval


class DocumentApprovalSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.display_name", read_only=True)

    class Meta:
        model = DocumentApproval
        fields = [
            "id",
            "user",
            "user_name",
            "role_code",
            "decision",
            "comment",
            "ip_address",
            "created_at",
        ]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    doc_type_display = serializers.CharField(source="get_doc_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    approved_by_name = serializers.CharField(
        source="approved_by.display_name",
        read_only=True,
        allow_null=True,
    )
    download_url = serializers.SerializerMethodField()
    approvals = DocumentApprovalSerializer(many=True, read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "doc_type",
            "doc_type_display",
            "number",
            "status",
            "status_display",
            "application",
            "qr_token",
            "approved_by",
            "approved_by_name",
            "approved_at",
            "download_url",
            "approvals",
            "created_at",
        ]
        read_only_fields = fields

    def get_download_url(self, obj: Document) -> str | None:
        if not obj.pdf_file:
            return None
        request = self.context.get("request")
        path = f"/api/documents/{obj.pk}/download/"
        return request.build_absolute_uri(path) if request else path


class PublicDocumentSerializer(serializers.ModelSerializer):
    doc_type_display = serializers.CharField(source="get_doc_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Document
        fields = [
            "doc_type_display",
            "number",
            "status_display",
            "approved_at",
            "created_at",
        ]
