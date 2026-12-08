from __future__ import annotations

import io
import os
from pathlib import Path
from xml.sax.saxutils import escape

import qrcode
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .models import Document, DocumentApproval

FONT_NAME = "AFSFont"
FONT_BOLD = "AFSFont-Bold"


def _font_candidates() -> tuple[list[Path], list[Path]]:
    env_font = os.getenv("PDF_FONT_PATH")
    regular_candidates = [
        Path(env_font) if env_font else None,
        Path(settings.BASE_DIR) / "apps" / "documents" / "fonts" / "DejaVuSans.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    bold_candidates = [
        Path(settings.BASE_DIR) / "apps" / "documents" / "fonts" / "DejaVuSans-Bold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ]
    return (
        [p for p in regular_candidates if p and p.exists()],
        [p for p in bold_candidates if p and p.exists()],
    )


def register_fonts() -> None:
    if FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return
    regular, bold = _font_candidates()
    if not regular:
        raise RuntimeError(
            "Не найден шрифт с кириллицей. Укажите PDF_FONT_PATH или положите "
            "DejaVuSans.ttf в backend/apps/documents/fonts/."
        )
    pdfmetrics.registerFont(TTFont(FONT_NAME, str(regular[0])))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold[0] if bold else regular[0])))


def _fmt_date(value) -> str:
    if not value:
        return "—"
    return timezone.localtime(value).strftime("%d.%m.%Y") if hasattr(value, "hour") else value.strftime("%d.%m.%Y")


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text)), style)


def _qr_png(url: str) -> bytes:
    qr = qrcode.QRCode(version=None, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def build_permission_pdf(document: Document, *, public_base_url: str | None = None) -> bytes:
    register_fonts()
    application = document.application
    base = public_base_url or settings.PUBLIC_BASE_URL
    verify_url = f"{base.rstrip('/')}/verify/{document.qr_token}"

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Разрешение {document.number}",
        author="Аэрофотосъёмка ГШ ВС",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "AFSTitle",
        parent=styles["Title"],
        fontName=FONT_BOLD,
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    subtitle = ParagraphStyle(
        "AFSSubtitle",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=10,
        leading=14,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#555555"),
    )
    normal = ParagraphStyle(
        "AFSNormal",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=10.5,
        leading=15,
        alignment=TA_LEFT,
    )
    small = ParagraphStyle(
        "AFSSmall",
        parent=normal,
        fontSize=9,
        textColor=colors.HexColor("#666666"),
    )
    status_style = ParagraphStyle(
        "AFSStatus",
        parent=normal,
        fontName=FONT_BOLD,
        fontSize=12,
        textColor=colors.HexColor("#1b5e20"),
        alignment=TA_CENTER,
    )

    rows = [
        ["Номер разрешения", document.number],
        ["Дата формирования", _fmt_date(document.created_at)],
        ["Заявитель", application.applicant.display_name],
        ["Организация", application.organization.name],
        ["УНП", application.organization.unp or "—"],
        ["Оператор БЛА", application.effective_operator_name or "—"],
        ["Телефон оператора", application.effective_operator_phone or "—"],
        ["Период АФС", f"{_fmt_date(application.valid_from)} — {_fmt_date(application.valid_to)}"],
        ["Площадь участка", f"{application.area_ha} га"],
        ["Тип ВС / БПЛА", application.aircraft_type],
        ["Регистрационный номер", application.aircraft_reg_number or "—"],
        ["Цель", application.purpose],
        ["Статус", "УТВЕРЖДЕНО"],
        ["Утвердил", document.approved_by.display_name if document.approved_by else "—"],
        ["Дата утверждения", _fmt_date(document.approved_at)],
    ]
    table = Table(
        [[_p(label, small), _p(value, normal)] for label, value in rows],
        colWidths=[48 * mm, 116 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d5dd")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f4f7")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    qr_image = Image(io.BytesIO(_qr_png(verify_url)), width=32 * mm, height=32 * mm)
    qr_table = Table(
        [[qr_image, _p(f"Проверка документа: {verify_url}", small)]],
        colWidths=[38 * mm, 126 * mm],
    )
    qr_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))

    story = [
        _p("РАЗРЕШЕНИЕ", title),
        _p("на проведение аэрофотосъёмки территории Республики Беларусь", subtitle),
        Spacer(1, 8 * mm),
        table,
        Spacer(1, 6 * mm),
        _p("Документ утверждён в электронной системе. ЭЦП на текущем этапе не применяется.", small),
        Spacer(1, 6 * mm),
        qr_table,
        Spacer(1, 8 * mm),
        _p(
            "Настоящее разрешение действительно в указанный период и на указанном участке. "
            "Материалы АФС подлежат контрольному просмотру в порядке, установленном регламентом.",
            small,
        ),
    ]
    doc.build(story)
    return buffer.getvalue()


def build_control_act_pdf(
    document: Document,
    *,
    public_base_url: str | None = None,
) -> bytes:
    register_fonts()
    application = document.application
    batch = getattr(application, "material_batch", None)
    files = list(batch.files.all()) if batch else []
    total_bytes = sum(file.size_bytes for file in files)
    base = public_base_url or settings.PUBLIC_BASE_URL
    verify_url = f"{base.rstrip('/')}/verify/{document.qr_token}"

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Акт контрольного просмотра АФС {document.number}",
        author="Аэрофотосъёмка ГШ ВС",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "AFSTitle",
        parent=styles["Title"],
        fontName=FONT_BOLD,
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    subtitle = ParagraphStyle(
        "AFSSubtitle",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=10,
        leading=14,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#555555"),
    )
    normal = ParagraphStyle(
        "AFSNormal",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=10.5,
        leading=15,
        alignment=TA_LEFT,
    )
    small = ParagraphStyle(
        "AFSSmall",
        parent=normal,
        fontSize=9,
        textColor=colors.HexColor("#666666"),
    )

    rows = [
        ["Номер акта", document.number],
        ["Дата формирования", _fmt_date(document.created_at)],
        ["Заявка", application.registry_number or f"#{application.pk}"],
        ["Заявитель", application.applicant.display_name],
        ["Организация", application.organization.name],
        ["УНП", application.organization.unp or "—"],
        ["Оператор БЛА", application.effective_operator_name or "—"],
        ["Период АФС", f"{_fmt_date(application.valid_from)} — {_fmt_date(application.valid_to)}"],
        ["Площадь участка", f"{application.area_ha} га"],
        ["Цель", application.purpose],
        ["Количество файлов", str(len(files))],
        ["Общий размер материалов", _fmt_size(total_bytes)],
        ["Решение", "Материалы приняты"],
        ["Комментарий", batch.review_comment if batch and batch.review_comment else "—"],
        [
            "Статус акта",
            "УТВЕРЖДЁН" if document.status == Document.Status.ISSUED else "ПРОЕКТ",
        ],
        ["Утвердил", document.approved_by.display_name if document.approved_by else "—"],
        ["Дата утверждения", _fmt_date(document.approved_at)],
    ]
    table = Table(
        [[_p(label, small), _p(value, normal)] for label, value in rows],
        colWidths=[48 * mm, 116 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d5dd")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f4f7")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    qr_image = Image(io.BytesIO(_qr_png(verify_url)), width=32 * mm, height=32 * mm)
    qr_table = Table(
        [[qr_image, _p(f"Проверка документа: {verify_url}", small)]],
        colWidths=[38 * mm, 126 * mm],
    )
    qr_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))

    story = [
        _p("АКТ", title),
        _p(
            "контрольного просмотра материалов аэрофотосъёмки",
            subtitle,
        ),
        Spacer(1, 8 * mm),
        table,
        Spacer(1, 6 * mm),
        _p(
            "Материалы АФС приняты по результатам контрольного просмотра. "
            "Документ утверждён в электронной системе. ЭЦП на текущем этапе "
            "не применяется.",
            small,
        ),
        Spacer(1, 6 * mm),
        qr_table,
    ]
    doc.build(story)
    return buffer.getvalue()


def _fmt_size(value: int) -> str:
    if value < 1024:
        return f"{value} Б"
    if value < 1024**2:
        return f"{value / 1024:.1f} КБ"
    if value < 1024**3:
        return f"{value / 1024**2:.1f} МБ"
    return f"{value / 1024**3:.2f} ГБ"


def attach_pdf(document: Document, *, public_base_url: str | None = None) -> None:
    if document.doc_type == Document.Type.CONTROL_ACT:
        pdf = build_control_act_pdf(document, public_base_url=public_base_url)
    else:
        pdf = build_permission_pdf(document, public_base_url=public_base_url)
    filename = f"{document.number.replace('/', '-')}.pdf"
    document.pdf_file.save(filename, ContentFile(pdf), save=True)


def create_control_act(
    application,
    user,
    *,
    comment: str = "",
    public_base_url: str | None = None,
) -> Document:
    """Формирует акт контрольного просмотра и закрывает заявку."""
    from apps.applications.models import Application
    from apps.applications.services import add_history, next_number
    from apps.materials.models import MaterialBatch

    batch = getattr(application, "material_batch", None)
    if batch is None or batch.files.count() == 0:
        raise ValueError("В заявке нет материалов для приёмки.")
    if batch.status != MaterialBatch.Status.SUBMITTED:
        raise ValueError("Материалы не находятся на рассмотрении.")
    if batch.files.exclude(status="ready").exists():
        raise ValueError("Дождитесь обработки всех загруженных файлов.")

    with transaction.atomic():
        document, created = Document.objects.select_for_update().get_or_create(
            application=application,
            doc_type=Document.Type.CONTROL_ACT,
            defaults={
                "number": next_number("document_control_act", "АКТ"),
                "status": Document.Status.DRAFT,
            },
        )
        now = timezone.now()
        document.status = Document.Status.ISSUED
        document.approved_by = user
        document.approved_at = now
        document.save(
            update_fields=[
                "status",
                "approved_by",
                "approved_at",
                "updated_at",
            ]
        )
        attach_pdf(document, public_base_url=public_base_url)
        if created or not DocumentApproval.objects.filter(
            document=document,
            decision=DocumentApproval.Decision.APPROVED,
        ).exists():
            DocumentApproval.objects.create(
                document=document,
                user=user,
                role_code=user.role,
                decision=DocumentApproval.Decision.APPROVED,
                comment=comment,
            )
        application.status = Application.Status.COMPLETED
        application.save(update_fields=["status", "updated_at"])
        add_history(
            application,
            Application.Status.COMPLETED,
            user=user,
            comment=(
                comment
                or "АФС принята. Акт контрольного просмотра сформирован. "
                "Заявка закрыта."
            ),
        )
    return document


def approve_permission(application, user, *, comment: str = "", ip_address: str | None = None) -> Document:
    """Утверждает разрешение, формирует PDF и фиксирует решение в аудите."""
    from apps.applications.models import Application
    from apps.applications.services import add_history, next_number

    if application.status in {
        Application.Status.REJECTED,
        Application.Status.WITHDRAWN,
        Application.Status.CANCELLED,
    }:
        raise ValueError("Заявку нельзя утвердить в текущем статусе.")

    with transaction.atomic():
        document, _ = Document.objects.select_for_update().get_or_create(
            application=application,
            doc_type=Document.Type.PERMISSION,
            defaults={
                "number": next_number("document_permission", "РАЗР"),
                "status": Document.Status.DRAFT,
            },
        )
        now = timezone.now()
        document.status = Document.Status.ISSUED
        document.approved_by = user
        document.approved_at = now
        document.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
        attach_pdf(document)
        DocumentApproval.objects.create(
            document=document,
            user=user,
            role_code=user.role,
            decision=DocumentApproval.Decision.APPROVED,
            comment=comment,
            ip_address=ip_address,
        )
        application.status = Application.Status.APPROVED
        application.approved_at = now
        application.save(update_fields=["status", "approved_at", "updated_at"])
        add_history(
            application,
            Application.Status.APPROVED,
            user=user,
            comment=comment or "Заявка одобрена.",
        )
    return document
