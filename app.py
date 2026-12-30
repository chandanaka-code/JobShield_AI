
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, send_file, session
)

from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired
)

from report_generator import generate_pdf_report
from werkzeug.utils import secure_filename
from pathlib import Path
from datetime import datetime
from email import policy
from email.parser import BytesParser
from urllib.parse import quote_plus
import os
import secrets
import sqlite3
import time
import json
import re
from message_detector import analyze_message
from job_recommender import recommend_jobs
from detector import (
    analyze_offer,
    analyze_communication,
    extract_text_from_file,
    analyze_sender_email,
    verify_company_domain,
    lookup_company_official_website,
)
from detector import analyze_email_headers
app = Flask(__name__)
IS_RENDER = os.environ.get("RENDER", "").lower() == "true"
HISTORY_ENABLED = True
app.secret_key = os.environ.get("JOBSHIELD_SECRET") or secrets.token_hex(32)
report_serializer = URLSafeTimedSerializer(
    app.secret_key,
    salt="jobshield-pdf-report"
)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = IS_RENDER


@app.after_request
def prevent_private_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(413)
def request_too_large(error):
    flash("Request exceeds the 10 MB limit. Please use a smaller file.", "error")
    return redirect(url_for("index"))

ROOT = Path(__file__).resolve().parent
UPLOAD_DIR = ROOT / "uploads"
DATA_DIR = ROOT / "data"

UPLOAD_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)

HISTORY_FILE = DATA_DIR / "history.json"
PRIVATE_HISTORY_DB = DATA_DIR / "private_history.sqlite3"
HISTORY_TTL = 24 * 60 * 60

ALLOWED_EXTENSIONS = {
    ".txt", ".pdf", ".png", ".jpg",
    ".jpeg", ".eml", ".docx"
}


def history_owner():
    if "history_owner" not in session:
        session["history_owner"] = secrets.token_hex(32)
    return session["history_owner"]


def private_history_connection():
    db = sqlite3.connect(PRIVATE_HISTORY_DB, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS history (
        owner TEXT NOT NULL, id TEXT NOT NULL,
        created REAL NOT NULL, record TEXT NOT NULL,
        PRIMARY KEY (owner, id)
    )""")
    db.execute("DELETE FROM history WHERE created < ?",
               (time.time() - HISTORY_TTL,))
    return db


def load_history():
    if not HISTORY_ENABLED:
        return []
    if IS_RENDER:
        owner = history_owner()
        db = private_history_connection()
        try:
            with db:
                rows = db.execute(
                    "SELECT record FROM history WHERE owner = ? ORDER BY id DESC LIMIT 100",
                    (owner,)
                ).fetchall()
            return [json.loads(row[0]) for row in rows]
        finally:
            db.close()
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_history(rows):
    if not HISTORY_ENABLED:
        return
    if IS_RENDER:
        owner = history_owner()
        db = private_history_connection()
        try:
            with db:
                if not rows:
                    db.execute("DELETE FROM history WHERE owner = ?", (owner,))
                else:
                    # Store only the new record; do not refresh old expiry times.
                    record = rows[0]
                    db.execute(
                        "INSERT OR IGNORE INTO history VALUES (?, ?, ?, ?)",
                        (owner, record["id"], time.time(), json.dumps(record, ensure_ascii=False))
                    )
                    db.execute("""DELETE FROM history WHERE owner = ? AND id NOT IN (
                        SELECT id FROM history WHERE owner = ? ORDER BY id DESC LIMIT 100
                    )""", (owner, owner))
        finally:
            db.close()
        return
    HISTORY_FILE.write_text(
        json.dumps(rows[:100], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def extract_company_name(text, supplied_name=""):
    """
    Prefer the company name entered by the user.
    Otherwise, look for a company name ending in a common
    legal suffix, such as Pvt Ltd, Limited, LLP, or Inc.
    """
    supplied_name = (supplied_name or "").strip()

    if supplied_name:
        return supplied_name

    # Recognize explicitly labelled names and common hiring sentences.
    for pattern in (
        r"(?im)^\s*(?:company(?: name)?|employer|organization)\s*[:\-]\s*([^\n]{1,100})$",
        r"(?m)^\s*([A-Z][A-Za-z0-9&.'-]*(?:[ \t]+[A-Z][A-Za-z0-9&.'-]*){0,5})[ \t]+(?:is[ \t]+(?:hiring|inviting|recruiting|offering|looking)|(?:invites|hires|seeks|offers))[ \t]+",
    ):
        match = re.search(pattern, text or "")
        if match:
            name = match.group(1).strip(" .,|-")
            if name.lower() not in {"we", "our company", "the company", "company", "employer"}:
                return name

    patterns = [
        re.compile(
            r"\b([A-Z][A-Za-z0-9&'.,() -]{0,65}?"
            r"(?:Private\s+Limited|Pvt\.?\s*Ltd\.?|"
            r"Limited|Ltd\.?|LLP|Incorporated|Inc\.?|"
            r"Corporation|Corp\.?))\b",
            re.IGNORECASE,
        )
    ]

    for line in (text or "").splitlines():
        line = line.strip()

        # Avoid extracting very long paragraphs as company names.
        if not line or len(line) > 180:
            continue

        for pattern in patterns:
            match = pattern.search(line)

            if match:
                name = match.group(1).strip(" .,|-")
                if name:
                    return name

    return ""


def make_company_search_url(company):
    """Create a search link, not a claim of official verification."""
    if not company:
        return ""

    return (
        "https://www.google.com/search?q="
        + quote_plus(company + " official website")
    )


@app.route("/", methods=["GET"])
def index():
    history = load_history()
    return render_template(
        "index.html",
        history=history[:5],
        total=len(history),
    )


@app.route("/analyze", methods=["POST"])
def analyze():

    text = (request.form.get("offer_text") or "").strip()
    sender = (request.form.get("sender_email") or "").strip()
    company = (request.form.get("company_name") or "").strip()

    official_domain = (
        request.form.get("official_domain") or ""
    ).strip()

    # --------------------------------------------------
    # 1. HANDLE FILE UPLOAD
    # --------------------------------------------------

    uploaded = request.files.get("offer_file")
    file_name = ""
    email_header_report = None

    if uploaded and uploaded.filename:

        safe_name = secure_filename(uploaded.filename)

        if not safe_name:
            flash("Please choose a valid filename.", "error")
            return redirect(url_for("index"))

        suffix = Path(safe_name).suffix.lower()

        if suffix not in ALLOWED_EXTENSIONS:
            flash(
                "Unsupported file type. Use TXT, PDF, PNG, JPG, DOCX, or EML.",
                "error",
            )
            return redirect(url_for("index"))

        target = UPLOAD_DIR / (
            datetime.now().strftime("%Y%m%d%H%M%S%f")
            + "_"
            + safe_name
        )

        uploaded.save(target)
        file_name = safe_name

        try:

            # ------------------------------------------
            # EML FILE PROCESSING
            # ------------------------------------------

            if suffix == ".eml":

                msg = BytesParser(
                    policy=policy.default
                ).parsebytes(target.read_bytes())

                # Analyze original email headers

                email_header_report = analyze_email_headers(msg)

                # Extract sender email address

                extracted_sender = email_header_report.get(
                    "from_email", ""
                )

                if extracted_sender == "Not available":
                    extracted_sender = ""

                # Compare manually entered sender with
                # the uploaded email's From address

                if (
                    sender
                    and extracted_sender
                    and sender.lower() != extracted_sender.lower()
                ):

                    email_header_report["warnings"].append(
                        "The manually entered recruiter email differs "
                        "from the uploaded email's From address."
                    )

                    email_header_report["status"] = "Needs review"

                    email_header_report["advice"].append(
                        "Confirm which sender address belongs to "
                        "the original recruitment email."
                    )

                # Prefer the uploaded email's sender address

                sender = extracted_sender or sender

                # Extract email body

                body = msg.get_body(
                    preferencelist=("plain",)
                )

                if body:

                    text = (
                        text + "\n\n" + body.get_content()
                    ).strip()

                elif msg.get_content_type() == "text/plain":

                    text = (
                        text + "\n\n" + msg.get_content()
                    ).strip()

            # ------------------------------------------
            # OTHER SUPPORTED FILE TYPES
            # ------------------------------------------

            else:

                extracted = extract_text_from_file(target)

                text = (
                    text + "\n\n" + extracted
                ).strip()

        except Exception:

            app.logger.exception(
                "Could not read uploaded file"
            )

            flash(
                "Could not read the uploaded file. "
                "Check the file format and try again.",
                "error",
            )

            return redirect(url_for("index"))

        finally:

            try:
                target.unlink()
            except OSError:
                pass

    # --------------------------------------------------
    # 2. VALIDATE INPUT
    # --------------------------------------------------

    if not text and not sender:

        flash(
            "Enter offer text, a sender email, or upload a file.",
            "error",
        )

        return redirect(url_for("index"))

    # --------------------------------------------------
    # 3. DETECT COMPANY NAME
    # --------------------------------------------------

    company = extract_company_name(text, company)

    # --------------------------------------------------
    # 4. LOOK UP COMPANY OFFICIAL WEBSITE
    # --------------------------------------------------

    company_lookup = lookup_company_official_website(
        company
    )

    detected_domain = company_lookup.get(
        "official_domain"
    )

    # Prefer independently discovered domain.
    # Fall back to manually entered domain.

    domain_to_check = detected_domain or official_domain

    # --------------------------------------------------
    # 5. JOB DESCRIPTION / OFFER ANALYSIS
    # --------------------------------------------------

    if text:

        content_report = analyze_offer(text)

    else:

        content_report = {
            "score": 0,
            "level": "Not assessed",
            "label": "No message text supplied",
            "reasons": [],
            "signals": [],
            "advice": [
                "Add the offer text for content analysis."
            ],
            "ml_prediction": None,
            "ml_score": None,
            "explanation": {"available": False, "fraud_features": [], "genuine_features": []},
        }

    # --------------------------------------------------
    # 6. COMMUNICATION FRAUD ANALYSIS
    # --------------------------------------------------

    if text:

        communication_report = analyze_communication(
            text
        )

    else:

        communication_report = {
            "status": "Not assessed",
            "prediction": "Not assessed",
            "fraud_probability": None,
            "message": "No communication text supplied.",
            "findings": [],
            "explanation": {"available": False, "fraud_features": [], "genuine_features": []},
        }

    # --------------------------------------------------
    # 7. SENDER EMAIL ANALYSIS
    # --------------------------------------------------

    if sender:

        sender_report = analyze_sender_email(
            sender,
            company,
            domain_to_check,
        )

    else:

        sender_report = {
            "score": 0,
            "level": "Not assessed",
            "reasons": [],
            "domain": "",
            "advice": [
                "Add the sender email address to assess "
                "sender-related warning signs."
            ],
        }

    # --------------------------------------------------
    # 8. COMPANY DOMAIN VERIFICATION
    # --------------------------------------------------

    company_report = verify_company_domain(
        company_name=company,
        official_domain=domain_to_check,
        sender_email=sender,
        source=(
            "wikidata"
            if detected_domain
            else "manual"
        ),
    )

    company_report["lookup"] = company_lookup

    # --------------------------------------------------
    # 9. CALCULATE COMBINED RISK SCORE
    # --------------------------------------------------

    content_score = content_report.get("score", 0)
    sender_score = sender_report.get("score", 0)

    sender_assessed = (
        sender_report.get("level") != "Not assessed"
    )

    content_assessed = (
        content_report.get("level") != "Not assessed"
    )

    # Combined risk calculation

    if sender_assessed and content_assessed:

        combined = round(
            content_score * 0.80
            + sender_score * 0.20
        )

    elif sender_assessed:

        combined = sender_score

    else:

        combined = content_score

    # Preserve the severity of a high-risk component

    if (
        content_score >= 60
        or sender_report.get("level") == "High risk"
    ):

        combined = max(combined, 60)

    elif (
        sender_report.get("level") == "Needs review"
        or content_report.get("level") == "Needs review"
    ):

        combined = max(combined, 30)

    # Determine overall risk category

    if combined >= 60:

        overall = "High risk"

    elif combined >= 30:

        overall = "Needs review"

    else:

        overall = "Lower risk"

    # Email header analysis remains independent
    # of the combined risk score.

    # --------------------------------------------------
    # 10. COMPANY SEARCH LINK
    # --------------------------------------------------

    company_search_url = make_company_search_url(
        company
    )

    # --------------------------------------------------
    # 11. EXTRACT JOB TITLE
    # --------------------------------------------------

    job_title_match = re.search(
        r"(?im)^\s*#{0,6}\s*job\s+title\s*[:\-]\s*(.+)$",
        text,
    )

    if job_title_match:

        job_title = job_title_match.group(1).strip()

        job_title = re.split(
            r"\s+(?:we are|we're|candidates|responsibilities)\b",
            job_title,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip()

    else:

        job_title = "Internship"

    # --------------------------------------------------
    # 12. GENERATE JOB RECOMMENDATIONS
    # --------------------------------------------------

    recommendations = recommend_jobs(
        company,
        job_title,
    )

    # --------------------------------------------------
    # 13. CREATE ANALYSIS RECORD
    # --------------------------------------------------

    record = {
        "id": datetime.now().strftime(
            "%Y%m%d%H%M%S%f"
        ),

        "time": datetime.now().strftime(
            "%Y-%m-%d %H:%M"
        ),

        "company": company or "Not detected",

        "company_search_url": company_search_url,

        "sender": sender or "Not provided",

        "file": file_name,

        "score": combined,

        "overall": overall,

        "content": content_report,

        "communication": communication_report,

        "sender_check": sender_report,

        "company_check": company_report,

        "email_headers": email_header_report,

        "text_preview": text[:240],
    }

    # --------------------------------------------------
    # 14. SAVE TO HISTORY
    # --------------------------------------------------

    if HISTORY_ENABLED:

        history = load_history()

        history.insert(0, record)

        save_history(history)

    # --------------------------------------------------
    # 15. GENERATE SECURE REPORT TOKEN
    # --------------------------------------------------

    report_token = report_serializer.dumps(record)

    # --------------------------------------------------
    # 16. DISPLAY FINAL REPORT
    # --------------------------------------------------

    return render_template(
        "report.html",
        report=record,
        recommendations=recommendations,
        report_token=report_token,
    )

@app.route("/download-report", methods=["POST"])
def download_report():

    token = request.form.get("report_token", "")

    if not token:
        flash("No analysis report available.", "error")
        return redirect(url_for("index"))

    try:
        report = report_serializer.loads(
            token,
            max_age=1800
        )

    except SignatureExpired:
        flash(
            "Report expired. Please analyze the offer again.",
            "error"
        )
        return redirect(url_for("index"))

    except BadSignature:
        flash("Invalid report data.", "error")
        return redirect(url_for("index"))

    try:
        pdf_buffer = generate_pdf_report(report)

        filename = (
            "JobShield_Report_"
            + str(report.get("id", "Analysis"))
            + ".pdf"
        )

        response = send_file(
            pdf_buffer,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename,
            max_age=0
        )

        response.headers["Cache-Control"] = "no-store"

        return response

    except Exception:
        app.logger.exception("PDF generation failed")

        flash(
            "Unable to generate the PDF report.",
            "error"
        )

        return redirect(url_for("index"))


@app.route("/message-check", methods=["GET", "POST"])
def message_check():
    result = None
    message = ""

    if request.method == "POST":
        message = (request.form.get("message") or "").strip()

        try:
            result = analyze_message(message)
        except (ValueError, FileNotFoundError) as error:
            flash(str(error), "error")
        except Exception:
            app.logger.exception("Message analysis failed")
            flash("Message analysis failed. Please try again.", "error")

    return render_template(
        "message.html",
        result=result,
        message=message,
    )
@app.route("/history")
def history():
    return render_template(
        "history.html",
        history=load_history(),
    )



@app.route("/evaluation")
def evaluation():
    import json
    from pathlib import Path

    evaluation_path = (
        Path(__file__).resolve().parent
        / "models"
        / "evaluation_metrics.json"
    )

    with open(evaluation_path, "r", encoding="utf-8") as file:
        results = json.load(file)

    report = results["classification_report"]
    cm = results["confusion_matrix"]

    metrics = {
        "accuracy": f"{results['accuracy'] * 100:.2f}%",
        "macro_precision": f"{report['macro avg']['precision']:.2f}",
        "macro_recall": f"{report['macro avg']['recall']:.2f}",
        "macro_f1": f"{report['macro avg']['f1-score']:.2f}",

        "genuine_precision": f"{report['Genuine']['precision']:.2f}",
        "genuine_recall": f"{report['Genuine']['recall']:.2f}",
        "genuine_f1": f"{report['Genuine']['f1-score']:.2f}",
        "genuine_support": report["Genuine"]["support"],

        "fraud_precision": f"{report['Fraudulent']['precision']:.2f}",
        "fraud_recall": f"{report['Fraudulent']['recall']:.2f}",
        "fraud_f1": f"{report['Fraudulent']['f1-score']:.2f}",
        "fraud_support": report["Fraudulent"]["support"],

        "tn": cm[0][0],
        "fp": cm[0][1],
        "fn": cm[1][0],
        "tp": cm[1][1],

        "test_samples": results["test_samples"]
    }

    return render_template(
        "evaluation.html",
        metrics=metrics
    )



@app.route("/company-check", methods=["GET", "POST"])
def company_check():
    result = None

    if request.method == "POST":
        company_name = request.form.get(
            "company_name", ""
        ).strip()

        manual_domain = request.form.get(
            "official_domain", ""
        ).strip()

        sender_email = request.form.get(
            "sender_email", ""
        ).strip()

        # Automatically look up the company website
        company_lookup = lookup_company_official_website(
            company_name
        )

        # Prefer the independently discovered domain.
        # Use the manually entered domain if lookup fails.
        detected_domain = (
            company_lookup.get("official_domain")
            or manual_domain
        )

        # Compare company domain with recruiter email
        result = verify_company_domain(
        company_name=company_name,
        official_domain=detected_domain,
        sender_email=sender_email,
        source=(
        "wikidata"
        if company_lookup.get("official_domain")
        else "manual"
    ),
)

        result["lookup"] = company_lookup

    return render_template("company.html", result=result)


@app.route("/clear-history", methods=["POST"])
def clear_history():
    if not HISTORY_ENABLED:
        return redirect(url_for("index"))
    save_history([])
    flash("Analysis history cleared.", "success")
    return redirect(url_for("history"))


if __name__ == "__main__":
    app.run(debug=False)
