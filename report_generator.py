"""
report_generator.py  —  SAGE Part A + Part B
Generate a clean PDF report from evaluation results.
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_report(evaluation: dict, output_path: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm
    )

    styles = getSampleStyleSheet()
    elements = []

    BLUE        = colors.HexColor("#2563EB")
    GREEN       = colors.HexColor("#16A34A")
    RED         = colors.HexColor("#DC2626")
    ORANGE      = colors.HexColor("#D97706")
    LIGHT_BLUE  = colors.HexColor("#EFF6FF")
    LIGHT_GREEN = colors.HexColor("#F0FDF4")
    LIGHT_GRAY  = colors.HexColor("#F9FAFB")
    DARK        = colors.HexColor("#1E293B")

    title_style    = ParagraphStyle("Title",    parent=styles["Title"],    fontSize=20, textColor=BLUE,        spaceAfter=4,  alignment=TA_CENTER)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"],   fontSize=11, textColor=colors.gray, alignment=TA_CENTER)
    heading_style  = ParagraphStyle("Heading",  parent=styles["Heading2"], fontSize=13, textColor=BLUE,        spaceBefore=14, spaceAfter=6)
    normal         = ParagraphStyle("Body",     parent=styles["Normal"],   fontSize=9.5, textColor=DARK,       leading=14)
    small          = ParagraphStyle("Small",    parent=styles["Normal"],   fontSize=8.5, textColor=colors.gray, leading=12)
    bold           = ParagraphStyle("Bold",     parent=styles["Normal"],   fontSize=9.5, textColor=DARK,       fontName="Helvetica-Bold")
    green_text     = ParagraphStyle("Green",    parent=styles["Normal"],   fontSize=8.5, textColor=GREEN,      leading=12)
    red_text       = ParagraphStyle("Red",      parent=styles["Normal"],   fontSize=8.5, textColor=RED,        leading=12)

    totals = evaluation["totals"]

    # ── Header ──────────────────────────────────────────────────────────────
    elements.append(Paragraph("Smart Auto Grading Engine (SAGE)", title_style))
    elements.append(Paragraph(
        f"Subject: {evaluation.get('subject', 'N/A')} &nbsp;|&nbsp; "
        f"Student: {evaluation.get('student_name', 'N/A')}",
        subtitle_style
    ))
    elements.append(Spacer(1, 10))
    elements.append(HRFlowable(width="100%", thickness=2, color=BLUE))
    elements.append(Spacer(1, 10))

    # ── Summary table ────────────────────────────────────────────────────────
    summary_data = [
        ["Part A Score", "Part B Score", "Total Score", "Percentage", "Grade"],
        [
            f"{totals['part_a_total']} / {totals['part_a_max']}",
            f"{totals['part_b_total']} / {totals['part_b_max']}",
            f"{totals['grand_total']} / {totals['grand_max']}",
            f"{totals['percentage']}%",
            totals['grade'].split("(")[0].strip()
        ]
    ]
    col_w = [3.2*cm, 3.2*cm, 3.5*cm, 3.2*cm, 4.1*cm]
    summary_table = Table(summary_data, colWidths=col_w)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), BLUE),
        ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
        ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, 0), 9),
        ("FONTSIZE",    (0, 1), (-1, 1), 11),
        ("FONTNAME",    (0, 1), (-1, 1), "Helvetica-Bold"),
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("ROWHEIGHT",   (0, 0), (-1, 0), 22),
        ("ROWHEIGHT",   (0, 1), (-1, 1), 28),
        ("BACKGROUND",  (0, 1), (-1, 1), LIGHT_BLUE),
        ("TEXTCOLOR",   (3, 1), (3, 1), BLUE),
        ("GRID",        (0, 0), (-1, -1), 0.5, colors.lightgrey),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 18))

    # ── Part A ───────────────────────────────────────────────────────────────
    elements.append(Paragraph("Part A — Very Short Answers (1 Mark Each)", heading_style))

    # Build a compact 2-column grid for Part A
    part_a = evaluation.get("part_a", [])
    a_rows = []
    for idx in range(0, len(part_a), 2):
        left  = part_a[idx]
        right = part_a[idx + 1] if idx + 1 < len(part_a) else None

        def cell(r):
            if r is None:
                return Paragraph("", normal)
            override    = r.get("teacher_override")
            final_marks = override if override is not None else r["marks_awarded"]
            override_note = " ✎" if override is not None else ""
            color_style = green_text if final_marks == 1 else red_text
            mark_label = "✔ 1/1" if final_marks == 1 else "✘ 0/1"
            content = (
                f"<b>{r['question']}</b> — {mark_label}{override_note}<br/>"
                f"<font color='grey'>Student: </font>{r['student_answer'] or '<i>Not attempted</i>'}<br/>"
                f"<font color='grey'>Correct: </font>{r['correct_answer']}<br/>"
                f"<font color='grey'>Note: </font>{r['ai_feedback']}"
            )
            return Paragraph(content, small)

        a_rows.append([cell(left), cell(right)])

    a_table = Table(a_rows, colWidths=[8.6*cm, 8.6*cm])
    a_table.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [LIGHT_GRAY, colors.white]),
    ]))
    elements.append(a_table)

    part_a_total = totals["part_a_total"]
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        f"<b>Part A Total: {part_a_total} / {totals['part_a_max']}</b>",
        ParagraphStyle("PartATotal", parent=styles["Normal"], fontSize=10,
                       textColor=BLUE, alignment=TA_LEFT)
    ))
    elements.append(Spacer(1, 16))

    # ── Part B ───────────────────────────────────────────────────────────────
    elements.append(Paragraph("Part B — Long Answers (10 Marks Each)", heading_style))

    for r in evaluation.get("part_b", []):
        override    = r.get("teacher_override")
        final_marks = override if override is not None else r["marks_awarded"]
        override_note = "  ✎ (Teacher Override)" if override is not None else ""

        unit_data = [[
            Paragraph(f"<b>{r['unit']} — {r['question']}</b>", bold),
            Paragraph(f"<b>Marks: {final_marks}/{r['max_marks']}{override_note}</b>", bold)
        ]]
        unit_table = Table(unit_data, colWidths=[12*cm, 5.2*cm])
        unit_table.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), LIGHT_BLUE),
            ("GRID",          (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("TOPPADDING",    (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ]))
        elements.append(unit_table)

        if r["question"] != "Not attempted":
            detail_data = [
                ["AI Feedback:", Paragraph(r.get("ai_feedback", ""), normal)],
            ]
            if r.get("concepts_covered"):
                detail_data.append(["Covered:", Paragraph(", ".join(r["concepts_covered"]), small)])
            if r.get("concepts_missing"):
                detail_data.append(["Missing:", Paragraph(", ".join(r["concepts_missing"]), small)])

            detail_table = Table(detail_data, colWidths=[2.5*cm, 14.7*cm])
            detail_table.setStyle(TableStyle([
                ("FONTNAME",      (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE",      (0, 0), (-1, -1), 8.5),
                ("VALIGN",        (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING",    (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING",   (0, 0), (0, -1), 8),
                ("TEXTCOLOR",     (0, 0), (0, -1), colors.gray),
            ]))
            elements.append(detail_table)
        else:
            elements.append(Paragraph("Not attempted", small))

        elements.append(Spacer(1, 8))

    # ── Footer ───────────────────────────────────────────────────────────────
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.lightgrey))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(
        "Generated by Smart Auto Grading Engine (SAGE) | Marks marked ✎ were overridden by the teacher.",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7.5,
                       textColor=colors.gray, alignment=TA_CENTER)
    ))

    doc.build(elements)
    print(f"✅ Report saved to: {output_path}")
