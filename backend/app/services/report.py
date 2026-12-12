"""One-page A4 PDF report for a patient to take to a clinician."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.questions import QUESTIONS
from app.schemas import AssessmentResult
from app.services.assessment import LEVEL_LABELS
from app.services.ml import FEATURE_LABELS
from app.services.rules import RED_FLAG_REASONS

PLUM = colors.HexColor("#783C55")
ROSE = colors.HexColor("#FFF1F5")
LEVEL_COLORS = {
    "urgent": colors.HexColor("#B91C1C"),
    "high": colors.HexColor("#BE123C"),
    "moderate": colors.HexColor("#B45309"),
    "low": colors.HexColor("#047857"),
}
RED_FLAG_LABELS = {
    "sudden_severe_pain": "Sudden severe pelvic pain",
    "missed_period_with_pain": "Missed period with pelvic pain",
    "fever_with_pelvic_pain": "Fever with pelvic pain",
    "heavy_bleeding_with_dizziness": "Heavy bleeding with dizziness",
}
CLINICIAN_QUESTIONS = [
    "Could my symptoms be caused by endometriosis?",
    "Which tests or scans would you recommend next?",
    "What can I do now to manage the pain, and when should I come back?",
]
QUESTION_TYPES = {q["key"]: q["type"] for q in QUESTIONS}
# Patients see words, not log-odds (cut-off: schemas.STRONG_IMPACT).
STRENGTH_TEXT = {"a_lot": "Raised your result a lot", "somewhat": "Raised your result somewhat"}
DISCLAIMER = ("Decision support only. This is not a diagnosis. The model was trained on simulated "
              "data and has not been clinically validated.")


def _format_answer(key: str, value) -> str:
    kind = QUESTION_TYPES.get(key)
    if kind == "yesno":
        return "Yes" if value in (1, True) else "No"
    if key == "chronic_pain_level":
        return f"{float(value):g} / 10"
    if key == "days_missed_per_month":
        return f"{int(value)} day" + ("" if int(value) == 1 else "s")
    return str(value)


def _table(rows: list[list], widths: list[float], header: bool = True) -> Table:
    table = Table(rows, colWidths=widths)
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#E5D5DC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), PLUM),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROSE]),
        ]
    table.setStyle(TableStyle(style))
    return table


def build_pdf(assessment: AssessmentResult) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        title=f"ENDOSIGNAL report {assessment.ref_code}",
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=12)
    h2 = ParagraphStyle("h2", parent=styles["Normal"], fontName="Helvetica-Bold",
                        fontSize=10.5, textColor=PLUM, spaceBefore=8, spaceAfter=3)
    width = A4[0] - 3.6 * cm
    story: list = []

    story.append(Paragraph("ENDOSIGNAL", ParagraphStyle(
        "title", parent=styles["Title"], fontSize=20, textColor=PLUM, alignment=0, spaceAfter=0)))
    story.append(Paragraph("Symptom summary for your clinician - endometriosis decision support", body))
    story.append(Spacer(1, 0.3 * cm))

    date_str = assessment.created_at.strftime("%d %b %Y, %H:%M UTC")
    meta = [[
        Paragraph(f"<b>Reference</b><br/>{escape(assessment.ref_code)}", body),
        Paragraph(f"<b>Date</b><br/>{date_str}", body),
        Paragraph(f"<b>Channel</b><br/>{assessment.channel.upper()}", body),
    ]]
    story.append(_table(meta, [width / 3] * 3, header=False))
    story.append(Spacer(1, 0.3 * cm))

    # Result banner
    prob = "" if assessment.probability is None else f" - estimated probability {assessment.probability:.0%}"
    story.append(Paragraph(
        f"Result: {LEVEL_LABELS.get(assessment.level, assessment.level)}{prob}",
        ParagraphStyle("banner", parent=body, fontName="Helvetica-Bold", fontSize=13,
                       textColor=colors.white, backColor=LEVEL_COLORS.get(assessment.level, PLUM),
                       borderPadding=(6, 8, 6, 8), leading=16),
    ))
    story.append(Spacer(1, 0.35 * cm))
    story.append(Paragraph(escape(assessment.advice), body))

    # Red flags (rules, never the model)
    story.append(Paragraph("Urgent warning signs (checked by rules)", h2))
    if assessment.urgent_reasons:
        for reason in assessment.urgent_reasons:
            story.append(Paragraph(f"<font color='#B91C1C'><b>YES</b></font> - {escape(reason)}", body))
    else:
        checked = ", ".join(RED_FLAG_LABELS[k].lower() for k in RED_FLAG_REASONS)
        story.append(Paragraph(f"None reported. Checked: {checked}.", body))

    # Top factors
    if assessment.top_factors:
        story.append(Paragraph("What raised your result", h2))
        rows = [["Factor", "Effect"]] + [
            [f.label, STRENGTH_TEXT.get(f.strength, STRENGTH_TEXT["somewhat"])]
            for f in assessment.top_factors
        ]
        story.append(_table(rows, [width * 0.6, width * 0.4]))

    # Answers, in question order with readable labels
    story.append(Paragraph("Answers", h2))
    if assessment.answers:
        rows = [["Question", "Answer"]]
        for q in QUESTIONS:
            key = q["key"]
            if key in assessment.answers:
                rows.append([FEATURE_LABELS.get(key, q["text_en"]), _format_answer(key, assessment.answers[key])])
        story.append(_table(rows, [width * 0.78, width * 0.22]))
    else:
        story.append(Paragraph("Symptom questions were not asked because an urgent warning sign was reported.", body))

    # Filled from the facility directory in Phase 3; never list facilities by hand here.
    story.append(Paragraph("Where to get checked", h2))
    if assessment.urgent:
        story.append(Paragraph("<b>Go to the nearest health facility today.</b>", body))
    story.append(Paragraph(
        "Take this report to a health facility with a clinician or gynaecology service. "
        "Facility suggestions will appear here in a later version.", body))

    story.append(Paragraph("Questions to ask your clinician", h2))
    for i, question in enumerate(CLINICIAN_QUESTIONS, 1):
        story.append(Paragraph(f"{i}. {question}", body))

    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(
        DISCLAIMER,
        ParagraphStyle("disc", parent=body, fontSize=8, textColor=colors.HexColor("#6B7280"),
                       backColor=colors.HexColor("#F9FAFB"), borderPadding=5),
    ))

    doc.build(story)
    return buf.getvalue()
