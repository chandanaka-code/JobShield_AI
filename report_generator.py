
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#14243a")
TEAL = colors.HexColor("#0d9488")
GREEN = colors.HexColor("#15803d")
ORANGE = colors.HexColor("#b76b12")
RED = colors.HexColor("#c03939")
LIGHT = colors.HexColor("#f4f7fb")


def generate_pdf_report(report):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=45,
        title="JobShield AI - Fraud Analysis Report",
        author="JobShield AI",
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="Brand",
        fontSize=25,
        leading=30,
        textColor=NAVY,
        fontName="Helvetica-Bold",
    ))

    styles.add(ParagraphStyle(
        name="Section",
        fontSize=13,
        leading=17,
        textColor=TEAL,
        fontName="Helvetica-Bold",
        spaceBefore=15,
        spaceAfter=8,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="Body",
        fontSize=10,
        leading=15,
        textColor=NAVY,
        spaceAfter=5,
        splitLongWords=True,
    ))

    styles.add(ParagraphStyle(
        name="Disclaimer",
        fontSize=9,
        leading=13,
        textColor=colors.grey,
    ))

    story = []

    def clean(value):
        if value is None or value == "":
            return "Not assessed"
        return escape(str(value))

    def paragraph(value):
        return Paragraph(clean(value), styles["Body"])

    def heading(title):
        story.append(
            Paragraph(title, styles["Section"])
        )

    def percentage(value):
        if value is None:
            return "Not assessed"

        try:
            return f"{float(value):.2f}%"
        except (TypeError, ValueError):
            return str(value)

    def add_table(rows):

        data = [
            [paragraph(label), paragraph(value)]
            for label, value in rows
        ]

        table = Table(
            data,
            colWidths=[175, doc.width - 175],
            hAlign="LEFT",
        )

        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1),
             0.5, colors.HexColor("#dce4ed")),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))

        story.append(table)
        story.append(Spacer(1, 8))

    def add_items(items, fallback):

        if not items:
            story.append(paragraph(fallback))
            return

        if isinstance(items, str):
            items = [items]

        for item in items:
            story.append(
                Paragraph(
                    "- " + clean(item),
                    styles["Body"],
                )
            )

    content = report.get("content") or {}
    communication = report.get("communication") or {}
    sender = report.get("sender_check") or {}
    company = report.get("company_check") or {}
    lookup = company.get("lookup") or {}

    # --------------------------------------------------
    # 1. REPORT HEADER
    # --------------------------------------------------

    story.append(
        Paragraph("JobShield AI", styles["Brand"])
    )

    story.append(
        paragraph("Recruitment Fraud Analysis Report")
    )

    story.append(
        paragraph(
            "AI-assisted job and internship safety screening"
        )
    )

    story.append(Spacer(1, 12))

    # --------------------------------------------------
    # 2. RECRUITMENT DETAILS
    # --------------------------------------------------

    heading("1. Recruitment Details")

    add_table([
        ("Report ID", report.get("id")),
        ("Analysis date", report.get("time")),
        ("Company name", report.get("company")),
        ("Recruiter email", report.get("sender")),
        ("Uploaded document",
         report.get("file") or "Not uploaded"),
    ])

    # --------------------------------------------------
    # 3. OVERALL RISK ASSESSMENT
    # --------------------------------------------------

    heading("2. Overall Risk Assessment")

    score = report.get("score", 0)
    overall = report.get("overall", "Not assessed")

    if score >= 60:
        risk_color = RED
    elif score >= 30:
        risk_color = ORANGE
    else:
        risk_color = GREEN

    risk_style = ParagraphStyle(
        name="RiskScore",
        fontSize=25,
        leading=32,
        fontName="Helvetica-Bold",
        textColor=risk_color,
        spaceAfter=8,
    )

    story.append(
        Paragraph(
            f"{clean(score)}/100",
            risk_style,
        )
    )

    story.append(
        Paragraph(
            clean(overall),
            ParagraphStyle(
                name="RiskLevel",
                fontSize=15,
                leading=20,
                fontName="Helvetica-Bold",
                textColor=risk_color,
            ),
        )
    )

    story.append(Spacer(1, 10))

    add_table([
        ("Content risk score",
         f"{content.get('score', 0)}/100"),
        ("Content risk level", content.get("level")),
        ("Sender risk score",
         f"{sender.get('score', 0)}/100"),
        ("Sender risk level", sender.get("level")),
    ])

    # --------------------------------------------------
    # 4. MACHINE LEARNING ANALYSIS
    # --------------------------------------------------

    heading("3. Machine Learning Analysis")

    prediction = content.get("ml_prediction")

    if prediction == 1:
        job_prediction = "Fraudulent"
    elif prediction == 0:
        job_prediction = "Genuine"
    else:
        job_prediction = "Not assessed"

    add_table([
        ("Job description ML prediction",
         job_prediction),

        ("Job description ML fraud score",
         percentage(content.get("ml_score"))),

        ("Communication ML prediction",
         communication.get("prediction")),

        ("Communication ML fraud score",
         percentage(
             communication.get("fraud_probability")
         )),
    ])

    story.append(paragraph(
        "Machine learning predictions are screening "
        "indicators and do not guarantee authenticity."
    ))

    # --------------------------------------------------
    # 5. COMPANY AND EMAIL VERIFICATION
    # --------------------------------------------------

    heading("4. Company and Recruiter Verification")

    add_table([
        ("Recruiter email", report.get("sender")),

        ("Detected sender domain",
         sender.get("domain")
         or company.get("sender_domain")),

        ("Company domain used for comparison",
         company.get("official_domain")),

        ("Company website from lookup",
         lookup.get("website")
         or lookup.get("official_website")),

        ("Email classification",
         company.get("warning_type")),

        ("Domain verification status",
         company.get("status")),

        ("Domain verification risk",
         company.get("risk_level")),
    ])

    story.append(paragraph(
        "A matching company domain does not prove "
        "the identity of the recruiter."
    ))

    # --------------------------------------------------
    # 6. DETECTED WARNING SIGNS
    # --------------------------------------------------

    heading("5. Content Warning Signs")

    add_items(
        content.get("reasons"),
        "No specific content warning signs reported.",
    )

    heading("6. Detected Fraud Indicators")

    add_items(
        content.get("signals"),
        "No specific fraud indicators reported.",
    )

    heading("7. Recruiter Email Warning Signs")

    add_items(
        sender.get("reasons"),
        "No specific sender warning signs reported.",
    )

    heading("8. Company Verification Findings")

    add_items(
        company.get("reasons"),
        "No additional company findings reported.",
    )

    # --------------------------------------------------
    # 7. SAFETY RECOMMENDATIONS
    # --------------------------------------------------

    heading("9. Safety Recommendations")

    recommendations = []

    for section in (content, sender, company):

        advice = section.get("advice") or []

        if isinstance(advice, str):
            advice = [advice]

        for item in advice:
            if item not in recommendations:
                recommendations.append(item)

    general_advice = [
        "Verify the offer through the official company "
        "careers website.",

        "Never share passwords, OTPs or unnecessary "
        "banking information.",

        "Avoid making recruitment payments before "
        "independent verification.",
    ]

    for item in general_advice:
        if item not in recommendations:
            recommendations.append(item)

    add_items(
        recommendations,
        "Verify the recruitment offer independently.",
    )

    # --------------------------------------------------
    # 8. DISCLAIMER
    # --------------------------------------------------

    heading("10. Disclaimer")

    story.append(
        Paragraph(
            "JobShield AI provides AI-assisted recruitment "
            "risk screening. This report is not definitive "
            "proof that an offer is genuine or fraudulent. "
            "Users should independently verify recruiters "
            "and employment offers before taking action.",
            styles["Disclaimer"],
        )
    )

    # --------------------------------------------------
    # 9. PAGE FOOTER
    # --------------------------------------------------

    def footer(canvas, document):

        canvas.saveState()

        canvas.setStrokeColor(TEAL)
        canvas.line(
            40, 35,
            A4[0] - 40, 35
        )

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)

        canvas.drawString(
            40, 22,
            "JobShield AI | Recruitment Safety Report"
        )

        canvas.drawRightString(
            A4[0] - 40,
            22,
            f"Page {document.page}"
        )

        canvas.restoreState()

    # --------------------------------------------------
    # 10. GENERATE PDF IN MEMORY
    # --------------------------------------------------

    doc.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer,
    )

    buffer.seek(0)

    return buffer
