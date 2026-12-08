from rest_framework import serializers

from .models import MaterialAnnotation, MaterialBatch, MaterialFile, MaterialUpload
from .services import presign_download


class MaterialAnnotationSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(
        source="author.display_name",
        read_only=True,
        allow_null=True,
    )
    resolved_by_name = serializers.CharField(
        source="resolved_by.display_name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = MaterialAnnotation
        fields = [
            "id",
            "file",
            "author",
            "author_name",
            "comment",
            "resolved",
            "resolved_by",
            "resolved_by_name",
            "resolved_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "file",
            "author",
            "author_name",
            "resolved",
            "resolved_by",
            "resolved_by_name",
            "resolved_at",
            "created_at",
        ]


class MaterialFileSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    download_url = serializers.SerializerMethodField()
    annotations = MaterialAnnotationSerializer(many=True, read_only=True)

    class Meta:
        model = MaterialFile
        fields = [
            "id",
            "original_name",
            "content_type",
            "size_bytes",
            "status",
            "status_display",
            "etag",
            "checksum_sha256",
            "metadata",
            "created_at",
            "download_url",
            "annotations",
        ]
        read_only_fields = fields

    def get_download_url(self, obj: MaterialFile) -> str | None:
        try:
            return presign_download(obj)
        except Exception:
            return None


class MaterialBatchSerializer(serializers.ModelSerializer):
    files = MaterialFileSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    submitted_by_name = serializers.CharField(
        source="submitted_by.display_name",
        read_only=True,
        allow_null=True,
    )
    reviewed_by_name = serializers.CharField(
        source="reviewed_by.display_name",
        read_only=True,
        allow_null=True,
    )
    review_decision_display = serializers.CharField(
        source="get_review_decision_display",
        read_only=True,
    )
    total_bytes = serializers.IntegerField(read_only=True)
    file_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = MaterialBatch
        fields = [
            "id",
            "status",
            "status_display",
            "total_bytes",
            "file_count",
            "files",
            "submitted_by",
            "submitted_by_name",
            "submitted_at",
            "review_decision",
            "review_decision_display",
            "review_comment",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MaterialAnnotationCreateSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=4000, allow_blank=False, trim_whitespace=True)


class MaterialAnnotationResolveSerializer(serializers.Serializer):
    resolved = serializers.BooleanField()


class MaterialReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(
        choices=[
            ("accepted", "Закрыть заявку и сформировать акт"),
            ("refused", "Отказать в выдаче акта"),
        ]
    )
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=4000,
    )

    def validate(self, attrs):
        if attrs["decision"] == "refused" and not attrs.get("comment", "").strip():
            raise serializers.ValidationError(
                {"comment": "Укажите причину отказа в выдаче акта."}
            )
        return attrs


class UploadInitSerializer(serializers.Serializer):
    filename = serializers.CharField(max_length=500)
    content_type = serializers.CharField(max_length=200, required=False, allow_blank=True)
    size_bytes = serializers.IntegerField(min_value=1)


class UploadInitResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialUpload
        fields = [
            "id",
            "upload_id",
            "storage_key",
            "filename",
            "content_type",
            "size_bytes",
            "part_size",
            "part_count",
            "status",
        ]
        read_only_fields = fields


class PartPresignSerializer(serializers.Serializer):
    part_numbers = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=200,
    )


class UploadedPartSerializer(serializers.Serializer):
    part_number = serializers.IntegerField(min_value=1)
    etag = serializers.CharField(max_length=200)


class CompleteUploadSerializer(serializers.Serializer):
    parts = UploadedPartSerializer(many=True, allow_empty=False)
    checksum_sha256 = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
    )
