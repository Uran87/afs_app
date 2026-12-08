from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.selectors import visible_applications
from apps.common.audit import log_event

from .models import Document
from .serializers import PublicDocumentSerializer


class DownloadDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request, pk: int):
        document = get_object_or_404(
            Document.objects.select_related("application"),
            pk=pk,
        )
        visible = visible_applications(request.user).filter(pk=document.application_id)
        if not visible.exists():
            raise Http404
        if not document.pdf_file:
            raise Http404
        log_event(
            request,
            "document.downloaded",
            entity_type="document",
            entity_id=document.pk,
        )
        return FileResponse(
            document.pdf_file.open("rb"),
            as_attachment=True,
            filename=f"{document.number}.pdf",
            content_type="application/pdf",
        )


class VerifyDocumentView(APIView):
    permission_classes = [AllowAny]
    serializer_class = PublicDocumentSerializer

    @extend_schema(responses={200: PublicDocumentSerializer})
    def get(self, request, token):
        document = get_object_or_404(Document, qr_token=token)
        return Response(PublicDocumentSerializer(document).data)
