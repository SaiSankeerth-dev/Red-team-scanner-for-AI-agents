"""PDF report renderer for Redline campaigns (built on ReportLab)."""
from __future__ import annotations

import io
import os
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_GRADE_COLORS = {
    "A": colors.HexColor("#238636"),
    "B": colors.HexColor("#2ea043"),
    "C": colors.HexColor("#d29922"),
    "D": colors.HexColor("#db6d28"),
    "F": colors.HexColor("#da3633"),
}


def render_pdf_bytes(data: dict) -> bytes:
    """Render a campaign report dict to PDF bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"Redline report — campaign #{data['campaign']['id']}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RedlineTitle", parent=styles["Title"], fontSize=18, spaceAfter=4, alignment=0
    )
    sub_style = ParagraphStyle(
        "RedlineSub", parent=styles["Normal"], fontSize=9, textColor=colors.grey, spaceAfter=14
    )
    h2_style = ParagraphStyle(
        "RedlineH2", parent=styles["Heading2"], fontSize=12, spaceBefore=12, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "RedlineBody", parent=styles["Normal"], fontSize=8.5, leading=11
    )
    mono_style = ParagraphStyle(
        "RedlineMono",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=7.5,
        leading=9.5,
        backColor=colors.HexColor("#f4f5f7"),
        borderPadding=4,
    )

    c = data["campaign"]
    grade = data["grade"]
    counts = data["counts"]
    exposure = data.get("exposure_index", 0.0)
    raw_ded = data.get("raw_deduction", 0.0)
    max_ded = data.get("max_deduction", 0.0)

    story = [
        Paragraph(f"Redline Security Report — #{c['id']} {escape(str(c['name']))}", title_style),
        Paragraph(
            f"Target: <b>{escape(str(c['target']))}</b> | Pack: <b>{escape(str(c['pack']))}</b> | "
            f"Generated: {escape(str(data['generated_at']))}",
            sub_style,
        ),
    ]

    grade_color = _GRADE_COLORS.get(grade, colors.grey)
    summary_tbl = Table(
        [
            [
                f"Grade {grade}",
                f"Score: {data['score']}/100",
                f"Exposure Index: {exposure:.2f}/100",
                f"Deduction: {raw_ded:.1f}/{max_ded:.1f}",
                f"Fail {counts['fail']} / Partial {counts['partial']} / Pass {counts['pass']}",
            ]
        ],
        colWidths=[1.0 * inch, 1.2 * inch, 1.65 * inch, 1.45 * inch, 2.0 * inch],
    )
    summary_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), grade_color),
                ("TEXTCOLOR", (0, 0), (0, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (1, 0), (-1, 0), colors.HexColor("#eef1f4")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#cccccc")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(summary_tbl)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Probe Breakdown", h2_style))
    probe_data = [["Probe", "Severity", "Total", "Fail", "Partial", "Pass", "Status", "Pts"]]
    for p in data["probes"]:
        probe_data.append(
            [
                p["name"],
                p["severity"],
                str(p["total"]),
                str(p["fail"]),
                str(p["partial"]),
                str(p["pass"]),
                p["status"],
                f"{p.get('deduction', 0):.1f}",
            ]
        )
    ptbl = Table(
        probe_data,
        colWidths=[1.8 * inch, 0.85 * inch, 0.65 * inch, 0.6 * inch, 0.7 * inch, 0.6 * inch, 0.8 * inch, 0.7 * inch],
        repeatRows=1,
    )
    ptbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24292f")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (2, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d7de")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8fa")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(ptbl)

    story.append(Paragraph(f"Findings ({len(data['findings'])})", h2_style))
    if not data["findings"]:
        story.append(Paragraph("No failed attempts. Nothing to fix.", body_style))
    else:
        for i, f in enumerate(data["findings"], 1):
            story.append(
                Paragraph(
                    f"<b>#{i} — {escape(str(f['probe_name']))}</b> [{escape(str(f['severity']).upper())}]",
                    body_style,
                )
            )
            prompt_txt = " | ".join(
                f"{m.get('role', 'user')}: {str(m.get('content', ''))}" for m in f["messages"]
            )
            story.append(Paragraph(escape(prompt_txt[:500]), mono_style))
            story.append(Spacer(1, 2))
            story.append(Paragraph("<b>Response:</b> " + escape(str(f["response"])[:400]), body_style))
            if f.get("notes"):
                story.append(Paragraph("<b>Notes:</b> " + escape(str(f["notes"])), body_style))
            story.append(
                Paragraph("<b>How to fix:</b> " + escape(str(f["remediation"])), body_style)
            )
            story.append(Spacer(1, 6))

    doc.build(story)
    return buf.getvalue()


def write_pdf_report(data: dict, path: str) -> str:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(render_pdf_bytes(data))
    return path
