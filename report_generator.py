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

    styles.add(ParagraphStyle(
        name="Warning",
        fontSize=10,
        leading=15,
        textColor=ORANGE,
        fontName="Helvetica-Bold",
        spaceBefore=6,
        spaceAfter=8,
    ))

    story = []

    # --------------------------------------------------
    # HELPER FUNCTIONS
    # --------------------------------------------------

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

    def risk_score(section):

        if str(section.get("level", "")).lower() == "not assessed":
            return "Not assessed"

        value = section.get("score")

        if value is None:
            return "Not assessed"

        return f"{value}/100"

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

        seen = set()

        for item in items:

            item = str(item)

            if item in seen:
                continue

            seen.add(item)

            story.append(
                Paragraph(
                    "- " + clean(item),
                    styles["Body"],
                )
            )

    def format_auth_result(value):

        if not value:
            return "Not available"

        value = str(value).strip()

        if value.lower() in (
            "not available",
            "not assessed",
            "",
        ):
            return "Not available"

        return "Reported " + value.upper()

    # --------------------------------------------------
    # EXTRACT REPORT DATA
    # --------------------------------------------------

    content = report.get("content") or {}

    communication = report.get("communication") or {}

    sender = report.get("sender_check") or {}

    company = report.get("company_check") or {}

    lookup = company.get("lookup") or {}

    email_headers = report.get("email_headers") or {}

    header_warnings = email_headers.get("warnings") or []

    if isinstance(header_warnings, str):
        header_warnings = [header_warnings]

    header_warnings = list(
        dict.fromkeys(header_warnings)
    )

    authentication_unavailable = all(
        str(
            email_headers.get(method)
            or "Not available"
        ).strip().lower() == "not available"
        for method in ("spf", "dkim", "dmarc")
    )

    if header_warnings:

        header_status = "Needs Review"

    elif authentication_unavailable:

        header_status = "Authentication Unavailable"

    else:

        header_status = "No Header Warning Detected"

    communication_warning = (
        str(
            communication.get("prediction", "")
        ).strip().lower() == "fraudulent"
    )

    # --------------------------------------------------
    # REPORT HEADER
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
    # 1. RECRUITMENT DETAILS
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
    # 2. OVERALL RISK ASSESSMENT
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
         risk_score(content)),

        ("Content risk level",
         content.get("level")),

        ("Sender risk score",
         risk_score(sender)),

        ("Sender risk level",
         sender.get("level")),
    ])

    story.append(paragraph(
        "The combined score is a screening score, "
        "not a confirmed fraud verdict or calibrated "
        "fraud probability."
    ))

    # Independent communication warning

    if communication_warning:

        story.append(
            Paragraph(
                "Communication Requires Review",
                styles["Warning"],
            )
        )

        story.append(paragraph(
            "The independent communication model detected "
            "a potentially fraudulent recruitment pattern. "
            "This warning does not directly change the "
            "combined risk score."
        ))

    # Independent email header warning

    if email_headers and header_warnings:

        story.append(
            Paragraph(
                "Email Headers Require Review",
                styles["Warning"],
            )
        )

        story.append(paragraph(
            f"{len(header_warnings)} email header warning "
            "indicator(s) were detected in the supplied email. "
            "Review these findings before responding."
        ))

        story.append(paragraph(
            "Email header findings are independent of "
            "the combined risk score and are not "
            "independently authenticated."
        ))

    elif email_headers and authentication_unavailable:

        story.append(
            Paragraph(
                "Email Authentication Unavailable",
                styles["Warning"],
            )
        )

        story.append(paragraph(
            "No SPF, DKIM or DMARC results were found "
            "in the supplied email headers. Missing "
            "authentication information does not establish "
            "email authenticity."
        ))

    # --------------------------------------------------
    # 3. MACHINE LEARNING ANALYSIS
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
    # 4. COMPANY AND RECRUITER VERIFICATION
    # --------------------------------------------------

    heading("4. Company and Recruiter Verification")

    add_table([
        ("Recruiter email",
         report.get("sender")),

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
    # 5. CONTENT WARNING SIGNS
    # --------------------------------------------------

    heading("5. Content Warning Signs")

    add_items(
        content.get("reasons"),
        "No specific content warning signs reported.",
    )

    # --------------------------------------------------
    # 6. DETECTED FRAUD INDICATORS
    # --------------------------------------------------

    heading("6. Detected Fraud Indicators")

    add_items(
        content.get("signals"),
        "No specific fraud indicators reported.",
    )

    # --------------------------------------------------
    # 7. RECRUITER EMAIL WARNING SIGNS
    # --------------------------------------------------

    heading("7. Recruiter Email Warning Signs")

    add_items(
        sender.get("reasons"),
        "No specific sender warning signs reported.",
    )

    # --------------------------------------------------
    # 8. COMPANY VERIFICATION FINDINGS
    # --------------------------------------------------

    heading("8. Company Verification Findings")

    add_items(
        company.get("reasons"),
        "No additional company findings reported.",
    )

    # --------------------------------------------------
    # 9. EMAIL HEADER ANALYSIS
    # Display only when an EML file was analyzed
    # --------------------------------------------------

    section_number = 9

    if email_headers:

        heading(
            f"{section_number}. Email Authentication Analysis"
        )

        story.append(paragraph(
            "Technical findings extracted from the "
            "uploaded EML file."
        ))

        add_table([
            ("Email header assessment",
             header_status),

            ("SPF - Sender server authorization",
             format_auth_result(
                 email_headers.get("spf")
             )),

            ("DKIM - Email signature authentication",
             format_auth_result(
                 email_headers.get("dkim")
             )),

            ("DMARC - Domain authentication and alignment",
             format_auth_result(
                 email_headers.get("dmarc")
             )),

            ("Header warning count",
             len(header_warnings)),

            ("Verification status",
             "Not independently verified"),
        ])

        heading("Extracted Email Information")

        add_table([
            ("From address",
             email_headers.get("from_email")
             or "Not available"),

            ("Reply-To address",
             email_headers.get("reply_to")
             or "Not available"),

            ("Return-Path",
             email_headers.get("return_path")
             or "Not available"),

            ("Sender domain",
             email_headers.get("from_domain")
             or "Not available"),

            ("Received header count",
             email_headers.get("received_count", 0)),
        ])

        heading("Detected Email Header Warning Signs")

        if header_warnings:

            add_items(
                header_warnings,
                "No configured header warnings detected.",
            )

        elif authentication_unavailable:

            story.append(paragraph(
                "Authentication results are unavailable. "
                "No configured header warning was detected, "
                "but email authenticity remains unverified."
            ))

        else:

            story.append(paragraph(
                "No configured header warning was detected. "
                "This does not establish email authenticity."
            ))

        heading("Email Safety Recommendations")

        add_items(
            email_headers.get("advice"),
            "Verify the original email through "
            "your email provider.",
        )

        heading("Authentication Limitations")

        story.append(paragraph(
            email_headers.get("note")
            or (
                "Authentication results are extracted "
                "from the supplied email headers. "
                "These headers may be incomplete or "
                "manipulated."
            )
        ))

        story.append(paragraph(
            "SPF, DKIM and DMARC values are reported "
            "results from the uploaded file, not "
            "independently verified authentication results."
        ))

        story.append(paragraph(
            "Reported authentication passes do not "
            "guarantee that the recruiter or job offer "
            "is genuine."
        ))

        story.append(paragraph(
            "Email header findings are independent of "
            "the combined risk score."
        ))

        section_number += 1

    # --------------------------------------------------
    # SAFETY RECOMMENDATIONS
    # --------------------------------------------------

    heading(
        f"{section_number}. Safety Recommendations"
    )

    recommendations = []

    # Prioritize email header warnings

    if header_warnings:

        recommendations.append(
            "Review the email authentication results "
            "using your original email provider before "
            "responding."
        )

    if email_headers and authentication_unavailable:

        recommendations.append(
            "Obtain the original email from your "
            "mail provider to review authentication results."
        )

    if communication_warning:

        recommendations.append(
            "Avoid responding to urgent or pressure-based "
            "recruitment requests without verification."
        )

    for section in (
        content,
        sender,
        company,
        email_headers,
    ):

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

    section_number += 1

    # --------------------------------------------------
    # DISCLAIMER
    # --------------------------------------------------

    heading(f"{section_number}. Disclaimer")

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

    if email_headers:

        story.append(Spacer(1, 5))

        story.append(
            Paragraph(
                "Email authentication values are extracted "
                "from the supplied file and are not "
                "independently authenticated.",
                styles["Disclaimer"],
            )
        )

    # --------------------------------------------------
    # PAGE FOOTER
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
    # GENERATE PDF IN MEMORY
    # --------------------------------------------------

    doc.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer,
    )

    buffer.seek(0)

    return buffer