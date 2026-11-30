"""Render a quarterly BAS-style summary as a printable PDF."""
from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .models import User
from .reports import QuarterlyReport


def render_bas_pdf(report: QuarterlyReport, user: User) -> bytes:
    """Return a PDF document (as bytes) for the given quarterly report."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"BAS summary {report.label}",
    )
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Quarterly GST / BAS Summary", styles["Title"]))
    story.append(Spacer(1, 4 * mm))

    entity = user.entity_name or user.email
    meta_rows = [
        ["Entity", entity],
        ["ABN", _format_abn(user.abn)],
        ["Period", report.label],
        ["Expenses counted", str(report.count)],
    ]
    meta = Table(meta_rows, colWidths=[40 * mm, 120 * mm])
    meta.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#555555")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta)
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("BAS figures (GST on purchases)", styles["Heading2"]))
    totals = [
        ["Total expenses", f"${report.total_amount}"],
        ["GST-inclusive expenses", f"${report.gst_inclusive_amount}"],
        ["GST on purchases (BAS label 1B)", f"${report.total_gst}"],
    ]
    totals_tbl = Table(totals, colWidths=[90 * mm, 70 * mm])
    totals_tbl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#eef4ff")),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(totals_tbl)
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("Spend by category", styles["Heading2"]))
    rows = [["Category", "Amount", "GST", "Count"]]
    for c in report.categories:
        rows.append([c.category, f"${c.amount}", f"${c.gst}", str(c.count)])
    if not report.categories:
        rows.append(["(no expenses in period)", "", "", ""])
    cat_tbl = Table(rows, colWidths=[80 * mm, 32 * mm, 28 * mm, 20 * mm])
    cat_tbl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3b66")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.append(cat_tbl)
    story.append(Spacer(1, 8 * mm))

    disclaimer = (
        "This summary is generated for record-keeping and is not lodged with the ATO. "
        "Verify all figures before preparing or submitting a Business Activity Statement. "
        "GST is calculated as 1/11th of GST-inclusive expenses at the 10% standard rate."
    )
    story.append(Paragraph(f"<i>{disclaimer}</i>", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()


def _format_abn(abn: str) -> str:
    digits = "".join(ch for ch in abn if ch.isdigit())
    if len(digits) == 11:
        return f"{digits[0:2]} {digits[2:5]} {digits[5:8]} {digits[8:11]}"
    return abn
