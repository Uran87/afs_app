from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.models import Application
from apps.applications.selectors import visible_applications
from apps.common.audit import log_event
from apps.notifications.models import Notification
from apps.notifications.services import notify_applicant, notify_staff

from .models import MaterialAnnotation, MaterialBatch, MaterialFile, MaterialUpload
from .serializers import (
    CompleteUploadSerializer,
    MaterialAnnotationCreateSerializer,
    MaterialAnnotationResolveSerializer,
    MaterialAnnotationSerializer,
    MaterialBatchSerializer,
    MaterialReviewSerializer,
    PartPresignSerializer,
    UploadInitResponseSerializer,
    UploadInitSerializer,
)
from .services import (
    abort_upload,
    accept_materials,
    complete_upload,
    create_upload,
    presign_download,
    presign_parts,
    refuse_control_act,
    submit_materials,
)


def _application_for_upload(user, pk: int) -> Application:
    application = get_object_or_404(visible_applications(user), pk=pk)
    if user.role != "applicant" or application.applicant_id != user.pk:
        raise PermissionError("Загружать материалы может только владелец заявки.")
    if application.status not in {
        Application.Status.APPROVED,
        Application.Status.MATERIALS_PENDING,
        Application.Status.MATERIALS_REVIEW,
        Application.Status.ACT_REFUSED,
    }:
        raise DjangoValidationError(
            "Загружать материалы можно после одобрения заявки и до её закрытия."
        )
    return application


def _upload_for_user(user, pk: int) -> MaterialUpload:
    upload = get_object_or_404(
        MaterialUpload.objects.select_related("batch__application"),
        pk=pk,
    )
    application = upload.batch.application
    visible = visible_applications(user).filter(pk=application.pk).exists()
    if not visible:
        raise PermissionError("Нет доступа к загрузке.")
    if user.role != "applicant" or application.applicant_id != user.pk:
        raise PermissionError("Нет доступа к загрузке.")
    return upload


class MaterialBatchView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: MaterialBatchSerializer})
    def get(self, request, pk: int):
        application = get_object_or_404(visible_applications(request.user), pk=pk)
        batch = (
            MaterialBatch.objects.prefetch_related(
                "files__annotations__author",
                "files__annotations__resolved_by",
            )
            .filter(application=application)
            .first()
        )
        if batch is None:
            return Response(
                {
                    "id": None,
                    "status": "empty",
                    "status_display": "Материалов нет",
                    "total_bytes": 0,
                    "file_count": 0,
                    "files": [],
                }
            )
        return Response(
            MaterialBatchSerializer(batch, context={"request": request}).data
        )


class SubmitMaterialsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: MaterialBatchSerializer})
    def post(self, request, pk: int):
        try:
            application = _application_for_upload(request.user, pk)
            batch = submit_materials(application, request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        log_event(
            request,
            "material.submitted",
            entity_type="material_batch",
            entity_id=batch.pk,
            details={"application": application.pk},
        )
        notify_staff(
            application,
            Notification.Event.MATERIALS_SUBMITTED,
            "Материалы отправлены на рассмотрение",
            (
                f"{application.registry_number or f'#{application.pk}'}: "
                "материалы АФС ожидают контрольного просмотра."
            ),
            actor=request.user,
        )
        return Response(
            MaterialBatchSerializer(batch, context={"request": request}).data
        )


class UploadInitView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=UploadInitSerializer,
        responses={201: UploadInitResponseSerializer},
    )
    def post(self, request, pk: int):
        try:
            application = _application_for_upload(request.user, pk)
            serializer = UploadInitSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            upload = create_upload(
                application,
                request.user,
                filename=serializer.validated_data["filename"],
                content_type=serializer.validated_data.get("content_type", ""),
                size_bytes=serializer.validated_data["size_bytes"],
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        log_event(
            request,
            "material.upload.initiated",
            entity_type="material_upload",
            entity_id=upload.pk,
            details={"application": application.pk, "size": upload.size_bytes},
        )
        return Response(
            UploadInitResponseSerializer(upload).data,
            status=status.HTTP_201_CREATED,
        )


class PresignPartsView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PartPresignSerializer

    @extend_schema(request=PartPresignSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, pk: int):
        try:
            upload = _upload_for_user(request.user, pk)
            serializer = PartPresignSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            parts = presign_parts(upload, serializer.validated_data["part_numbers"])
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"parts": parts})


class CompleteUploadView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CompleteUploadSerializer

    @extend_schema(request=CompleteUploadSerializer, responses={201: MaterialBatchSerializer})
    def post(self, request, pk: int):
        try:
            upload = _upload_for_user(request.user, pk)
            serializer = CompleteUploadSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            material = complete_upload(
                upload,
                serializer.validated_data["parts"],
                checksum_sha256=serializer.validated_data.get("checksum_sha256", ""),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        log_event(
            request,
            "material.upload.completed",
            entity_type="material_file",
            entity_id=material.pk,
            details={"application": upload.batch.application_id},
        )
        return Response(
            MaterialBatchSerializer(
                upload.batch,
                context={"request": request},
            ).data,
            status=status.HTTP_201_CREATED,
        )


class AbortUploadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk: int):
        try:
            upload = _upload_for_user(request.user, pk)
            abort_upload(upload)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReviewMaterialsView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MaterialReviewSerializer

    @extend_schema(
        request=MaterialReviewSerializer,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request, pk: int):
        if request.user.role not in {
            "officer",
            "chief",
            "admin",
        } and not request.user.is_superuser:
            return Response(
                {"detail": "Контрольный просмотр выполняет должностное лицо."},
                status=status.HTTP_403_FORBIDDEN,
            )

        application = get_object_or_404(
            visible_applications(request.user),
            pk=pk,
        )
        if application.status != Application.Status.MATERIALS_REVIEW:
            return Response(
                {
                    "detail": (
                        "Материалы должны находиться на рассмотрении."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = MaterialReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        decision = serializer.validated_data["decision"]
        comment = serializer.validated_data.get("comment", "").strip()

        try:
            if decision == "accepted":
                accept_materials(application, request.user, comment=comment)
            else:
                refuse_control_act(application, request.user, comment=comment)
        except DjangoValidationError as exc:
            return Response(
                {"detail": exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        log_event(
            request,
            f"material.review.{decision}",
            entity_type="application",
            entity_id=application.pk,
            details={"comment": comment},
        )
        if decision == "accepted":
            notify_applicant(
                application,
                Notification.Event.ACT_APPROVED,
                "Заявка закрыта",
                (
                    "АФС принята по результатам контрольного просмотра. "
                    "Сформирован акт контрольного просмотра АФС. "
                    "Заявка закрыта."
                ),
                actor=request.user,
            )
        else:
            notify_applicant(
                application,
                Notification.Event.ACT_REFUSED,
                "Отказано в выдаче акта",
                comment,
                actor=request.user,
            )
        from apps.applications.serializers import ApplicationDetailSerializer

        application.refresh_from_db()
        return Response(
            ApplicationDetailSerializer(
                application,
                context={"request": request},
            ).data
        )


class MaterialAnnotationCreateView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MaterialAnnotationCreateSerializer

    @extend_schema(
        request=MaterialAnnotationCreateSerializer,
        responses={201: MaterialAnnotationSerializer},
    )
    def post(self, request, pk: int):
        if request.user.role not in {
            "officer",
            "chief",
            "admin",
        } and not request.user.is_superuser:
            return Response(
                {"detail": "Замечания к материалам оставляет должностное лицо."},
                status=status.HTTP_403_FORBIDDEN,
            )
        material = get_object_or_404(
            MaterialFile.objects.select_related("batch__application"),
            pk=pk,
        )
        visible = visible_applications(request.user).filter(
            pk=material.batch.application_id
        )
        if not visible.exists():
            return Response({"detail": "Нет доступа."}, status=status.HTTP_404_NOT_FOUND)

        serializer = MaterialAnnotationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        annotation = MaterialAnnotation.objects.create(
            file=material,
            author=request.user,
            comment=serializer.validated_data["comment"],
        )
        log_event(
            request,
            "material.annotation.created",
            entity_type="material_file",
            entity_id=material.pk,
            details={"annotation": annotation.pk},
        )
        return Response(
            MaterialAnnotationSerializer(annotation).data,
            status=status.HTTP_201_CREATED,
        )


class MaterialAnnotationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_annotation(self, request, pk: int) -> MaterialAnnotation:
        annotation = get_object_or_404(
            MaterialAnnotation.objects.select_related(
                "file__batch__application",
                "author",
                "resolved_by",
            ),
            pk=pk,
        )
        visible = visible_applications(request.user).filter(
            pk=annotation.file.batch.application_id
        )
        if not visible.exists():
            raise Http404
        return annotation

    @extend_schema(
        request=MaterialAnnotationResolveSerializer,
        responses={200: MaterialAnnotationSerializer},
    )
    def patch(self, request, pk: int):
        if request.user.role not in {
            "officer",
            "chief",
            "admin",
        } and not request.user.is_superuser:
            return Response(
                {"detail": "Изменять замечания может должностное лицо."},
                status=status.HTTP_403_FORBIDDEN,
            )
        annotation = self._get_annotation(request, pk)
        serializer = MaterialAnnotationResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resolved = serializer.validated_data["resolved"]
        annotation.resolved = resolved
        annotation.resolved_by = request.user if resolved else None
        annotation.resolved_at = timezone.now() if resolved else None
        annotation.save(
            update_fields=["resolved", "resolved_by", "resolved_at"]
        )
        log_event(
            request,
            "material.annotation.updated",
            entity_type="material_file",
            entity_id=annotation.file_id,
            details={"annotation": annotation.pk, "resolved": resolved},
        )
        return Response(MaterialAnnotationSerializer(annotation).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk: int):
        if request.user.role not in {
            "officer",
            "chief",
            "admin",
        } and not request.user.is_superuser:
            return Response(
                {"detail": "Удалять замечания может должностное лицо."},
                status=status.HTTP_403_FORBIDDEN,
            )
        annotation = self._get_annotation(request, pk)
        annotation_id = annotation.pk
        annotation.delete()
        log_event(
            request,
            "material.annotation.deleted",
            entity_type="material_file",
            entity_id=annotation_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MaterialDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk: int):
        material = get_object_or_404(
            MaterialFile.objects.select_related("batch__application"),
            pk=pk,
        )
        visible = visible_applications(request.user).filter(
            pk=material.batch.application_id
        )
        if not visible.exists():
            return Response({"detail": "Нет доступа."}, status=status.HTTP_404_NOT_FOUND)
        try:
            url = presign_download(material)
        except Exception as exc:  # noqa: BLE001
            return Response(
                {"detail": f"Не удалось сформировать ссылку: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"url": url})
