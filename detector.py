
"""
JobShield AI — job offer fraud detection.

Combines:
- EMSCAD-trained machine-learning model (if available)
- Rule-based warning signals
- Sender email checks
- Company domain comparison
- TXT, PDF, DOCX, and image text extraction
- OCR for images and scanned PDFs

Scores are screening indicators, not definitive fraud verdicts
or calibrated real-world probabilities.
"""

from pathlib import Path
import re
import email.utils
import pytesseract
import requests
import joblib
from difflib import SequenceMatcher
# Cross-platform Tesseract OCR configuration
import platform

if platform.system() == "Windows":
    pytesseract.pytesseract.tesseract_cmd = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )
else:
    pytesseract.pytesseract.tesseract_cmd = "tesseract"


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

FREE_PROVIDERS = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "proton.me",
    "protonmail.com",
    "rediffmail.com",
}

URGENT_PHRASES = [
    ("pay registration fee", 25),
    ("registration fee", 18),
    ("processing fee", 18),
    ("security deposit", 22),
    ("pay to apply", 25),
    ("training fee", 18),
    ("guaranteed placement", 12),
    ("limited slots", 8),
    ("act immediately", 10),
    ("offer expires today", 10),
    ("send your aadhaar", 10),
    ("bank details", 12),
    ("otp", 12),
    ("whatsapp only", 8),
    ("no interview", 12),
    ("work from home", 3),
    ("earn per day", 8),
    ("refundable fee", 20),
]

URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>()]+", re.I)

MODEL_PATH = (
    Path(__file__).resolve().parent
    / "models"
    / "job_fraud_model.joblib"
)
COMMUNICATION_MODEL_PATH = (
     Path(__file__).resolve().parent / "models" / "communication_fraud_model.joblib"
)
COMPANY_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&.,' -]{1,70}?"
    r"(?:Private Limited|Pvt\.?\s*Ltd\.?|"
    r"Limited|Ltd\.?|LLP|Inc\.?|Corporation|Corp\.?))\b",
    re.IGNORECASE,
)

def extract_company_name(text, supplied_name=""):
    """Find a company name in the offer text."""
    if supplied_name.strip():
        
        return supplied_name.strip()

    for line in (text or "").splitlines():
        line = line.strip()
        match = COMPANY_RE.search(line)
        if match:
            return match.group(1).strip(" .,|-")

    return ""
_ML_MODEL = None
_ML_MODEL_LOADED = False




# --------------------------------------------------
# MACHINE-LEARNING MODEL
# --------------------------------------------------

def _load_job_model():
    """Load the trained model once, if it exists."""
    global _ML_MODEL, _ML_MODEL_LOADED

    if _ML_MODEL_LOADED:
        return _ML_MODEL

    _ML_MODEL_LOADED = True

    if not MODEL_PATH.exists():
        return None

    try:
        import joblib

        _ML_MODEL = joblib.load(MODEL_PATH)

    except Exception:
        _ML_MODEL = None

    return _ML_MODEL
_COMMUNICATION_MODEL = None

def load_communication_model():
    global _COMMUNICATION_MODEL

    if _COMMUNICATION_MODEL is None:
        if COMMUNICATION_MODEL_PATH.exists():
            _COMMUNICATION_MODEL = joblib.load(
                COMMUNICATION_MODEL_PATH
            )

    return _COMMUNICATION_MODEL


def _predict_job_fraud(text):
    """
    Return the model prediction, fraud-class score
    and ML feature contributions.
    """

    model = _load_job_model()

    if model is None or not text.strip():
        return None

    try:
        prediction = int(model.predict([text])[0])
        probability = None

        if hasattr(model, "predict_proba"):
            probabilities = model.predict_proba([text])[0]

            classes = list(
                getattr(model, "classes_", [])
            )

            if not classes and hasattr(model, "named_steps"):
                classifier = model.named_steps.get("classifier")

                if classifier is not None:
                    classes = list(
                        getattr(classifier, "classes_", [])
                    )

            if 1 in classes:
                probability = (
                    float(probabilities[classes.index(1)]) * 100
                )

            elif len(probabilities) > 1:
                probability = float(probabilities[-1]) * 100

        # Generate ML feature explanations.
        explanation = explain_ml_prediction(model, text)

        return {
            "prediction": prediction,
            "score": probability,
            "explanation": explanation,
        }

    except Exception:
        return None
# --------------------------------------------------
# EMAIL ANALYSIS
# --------------------------------------------------

def _domain(email_address):
    """Extract the domain from an email address."""
    parsed = email.utils.parseaddr(email_address)[1]

    if "@" not in parsed:
        return ""

    return parsed.rsplit("@", 1)[1].strip().lower().rstrip(".")




def analyze_sender_email(
    sender_email,
    company_name="",
    official_domain="",
):
    """Check recruiter email addresses for potential warning signs."""

    sender_email = (sender_email or "").strip()
    parsed = email.utils.parseaddr(sender_email)[1]

    reasons = []
    advice = []
    score = 0
    domain = ""
    domain_classification = "Not assessed"

    # 1. Validate email format
    if not parsed or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        parsed,
    ):
        reasons.append(
            "The sender address does not have a standard email format."
        )
        score = 25

    else:
        domain = parsed.rsplit("@", 1)[1].lower().strip()

        # 2. Classify the recruiter domain once
        domain_classification = classify_recruiter_domain(
            company_name,
            domain,
            official_domain,
        )

        if domain_classification == "Official domain match":
            reasons.append(
                "The sender domain matches the verified official "
                "company domain."
            )

        elif domain_classification == "Public email provider":
            reasons.append(
                f"The sender uses a public email provider ({domain}) "
                "instead of a company-specific domain."
            )
            score += 15

        elif domain_classification == "Possible lookalike domain":
            reasons.append(
                "The sender domain resembles the company name but "
                "does not match its verified official domain."
            )
            score += 50

        elif domain_classification == "Unverified external domain":
            reasons.append(
                "The sender domain could not be verified against "
                "the company's official domain."
            )
            score += 20

        # 3. Check unusual domain patterns separately
        domain_name = domain.split(".")[0]

        if re.search(r"\d{3,}", domain) or len(domain_name) > 28:
            reasons.append(
                "The domain contains an unusual number pattern "
                "or an unusually long name."
            )
            score += 10

        # 4. If no warning was detected
        if not reasons:
            reasons.append(
                "No obvious email-address warning was found. "
                "This does not prove the sender is genuine."
            )

    # 5. Recommendations
    if not official_domain:
        advice.append(
            "Verify the company's official website independently "
            "and compare its domain with the sender address."
        )

    advice.extend([
        "Check SPF, DKIM and DMARC authentication results "
        "in the original email headers.",
        "Check whether the sender is listed on the company's "
        "official careers or contact page.",
        "Never share OTPs, passwords, bank details or make "
        "payments based only on an email.",
    ])

    score = min(100, score)

    # 6. Risk classification
    if score >= 50:
     level = "High risk"
    elif score >= 15:
     level = "Needs review"
    else:
     level = "Lower apparent risk"

    return {
        "score": score,
        "level": level,
        "domain": domain,
        "domain_classification": domain_classification,
        "reasons": reasons,
        "advice": advice,
    }


# --------------------------------------------------
# JOB OFFER ANALYSIS
# --------------------------------------------------

def analyze_offer(text):
    """Analyze job-offer text using ML and rule-based fraud detection."""

    text = (text or "").strip()
    lower = text.lower()

    heuristic_score = 0
    reasons = []
    signals = []
    advice = []

    empty_explanation = {
        "available": False,
        "fraud_features": [],
        "genuine_features": [],
    }

    if not text:
        return {
            "score": 0,
            "level": "Not assessed",
            "label": "No message text supplied",
            "reasons": [],
            "signals": [],
            "advice": ["Add offer text for content analysis."],
            "ml_prediction": None,
            "ml_score": None,
            "explanation": empty_explanation,
        }

    # Detect statements that explicitly say no fee is required
    fee_negation = re.search(
        r"\b(?:there\s+(?:is|are)\s+)?"
        r"(?:no|without|zero)\s+"
        r"(?:(?:registration|application|processing|"
        r"security|training)\s+)?"
        r"fees?\b"
        r"(?:\s*,?\s*(?:(?:and|or)\s+)?"
        r"(?:any\s+)?"
        r"(?:(?:registration|application|processing|"
        r"security|training)\s+)?"
        r"(?:fees?|payment|charges?))*"
        r"\s+(?:is\s+|are\s+)?"
        r"(?:required|needed|charged)\b",
        lower
    )

    # 1. Existing suspicious phrase detection
    for phrase, weight in URGENT_PHRASES:

        if phrase in lower:

            if phrase in (
                "registration fee",
                "application fee",
                "processing fee",
                "security fee",
                "training fee"
            ) and fee_negation:
                continue

            heuristic_score += weight

            reasons.append(
                f"Contains the phrase '{phrase}'."
            )

            signals.append(phrase)

    # 2. Multiple links
    urls = URL_RE.findall(text)

    if len(urls) >= 3:
        heuristic_score += 8

        reasons.append(
            "Contains several links; inspect each destination carefully."
        )

        signals.append("multiple links")

    # 3. Payment requests in employment context
    payment = re.search(
        r"\b(?:pay|payment|transfer|deposit|registration fee|"
        r"processing fee|security fee|training fee)\b",
        lower
    )

    employment = re.search(
        r"\b(?:intern|internship|job|offer|placement|recruitment|"
        r"career|hiring)\w*\b",
        lower
    )

    if payment and employment and not fee_negation:

        heuristic_score += 25

        reasons.append(
            "Requests payment in connection with a job or internship."
        )

        signals.append("employment-related payment request")

    # 4. Sensitive information requests
    if re.search(r"\b(?:otp|one time password)\b", lower):

        heuristic_score += 35

        reasons.append(
            "Requests an OTP. Never share OTPs with recruiters or employers."
        )

        signals.append("OTP request")

    if re.search(
        r"\b(?:aadhaar|aadhar|pan card|bank details|bank account|"
        r"account number|debit card|credit card|password)\b",
        lower
    ):

        heuristic_score += 20

        reasons.append(
            "Requests sensitive personal or financial information."
        )

        signals.append("sensitive information request")

    # 5. Guaranteed placement claims
    if re.search(
        r"\b(?:guaranteed placement|guaranteed job|"
        r"100% placement|sure shot placement)\b",
        lower
    ):

        heuristic_score += 15

        reasons.append(
            "Makes an unusually strong guaranteed-placement claim."
        )

        signals.append("guaranteed placement")

    # 6. Selection without an interview
    if re.search(
        r"\b(?:selected without an interview|"
        r"no interview(?:\s+is)?\s+required|without interview)\b",
        lower
    ):

        heuristic_score += 15

        reasons.append(
            "Claims selection without a normal interview process."
        )

        signals.append("selection without interview")

    heuristic_score = min(100, heuristic_score)

    # 7. ML prediction
    ml = _predict_job_fraud(text)

    # Extract actual ML feature contributions
    explanation = (
        ml.get("explanation", empty_explanation)
        if ml is not None
        else empty_explanation
    )

    if ml is not None and ml["score"] is not None:

        blended_score = round(
            (heuristic_score + ml["score"]) / 2
        )

        # Do not let a low ML score cancel strong warning signals.
        score = max(heuristic_score, blended_score)

        ml_label = (
            "Fraudulent-like"
            if ml["prediction"] == 1
            else "Genuine-like"
        )

        reasons.insert(
            0,
            f"EMSCAD-trained model classified this text as {ml_label} "
            f"(model score: {ml['score']:.1f}/100; "
            "not a calibrated probability)."
        )

        label = "Machine-learning + rule-based screening"

    elif ml is not None:

        score = max(
            heuristic_score,
            100 if ml["prediction"] == 1 else 0
        )

        reasons.insert(
            0,
            "The trained EMSCAD model was used; "
            "probability scoring is unavailable."
        )

        label = "Machine-learning + rule-based screening"

    else:

        score = heuristic_score
        label = "Rule-based warning-signal screening"

    score = max(0, min(100, int(score)))

    # 8. Risk classification
    if score >= 60:
        level = "High risk"

    elif score >= 30:
        level = "Needs review"

    else:
        level = "Lower apparent risk"

    if not reasons:

        reasons.append(
            "No configured high-risk phrases were detected. "
            "This does not establish that the offer is legitimate."
        )

    # 9. Safety advice
    advice = [
        "Verify the vacancy on the company's official careers page, "
        "reached independently.",

        "Never pay an application, interview, equipment, training, "
        "or refundable security fee without independent verification.",

        "Never share OTPs, passwords or banking credentials with recruiters.",

        "Treat this score as a screening aid, not a probability or final verdict."
    ]

    if ml is None:

        advice.append(
            "The trained model was not loaded; this result uses "
            "rule-based checks only."
        )

    # 10. Return complete analysis with ML explanation
    return {
        "score": score,
        "level": level,
        "label": label,
        "reasons": reasons,
        "signals": signals,
        "advice": advice,

        "ml_prediction": (
            ml["prediction"]
            if ml is not None
            else None
        ),

        "ml_score": (
            round(ml["score"], 1)
            if ml is not None and ml["score"] is not None
            else None
        ),

        "explanation": explanation,
    }


# --------------------------------------------------
# COMPANY DOMAIN VERIFICATION
# --------------------------------------------------

def classify_recruiter_domain(
    company_name,
    sender_domain,
    official_domain="",
):
    """Classify the relationship between recruiter and company domains."""

    sender_domain = (sender_domain or "").lower().strip()
    official_domain = (official_domain or "").lower().strip()

    company_key = re.sub(
        r"[^a-z0-9]", "", (company_name or "").lower()
    )

    # Remove common company suffixes
    for suffix in ("limited", "ltd", "private", "pvt", "inc", "corporation"):
        if company_key.endswith(suffix):
            company_key = company_key[:-len(suffix)]

    if not sender_domain:
        return "Invalid or missing domain"

    # 1. Exact official domain or legitimate subdomain
    if official_domain and (
        sender_domain == official_domain
        or sender_domain.endswith("." + official_domain)
    ):
        return "Official domain match"

    # 2. Public email providers
    if sender_domain in FREE_PROVIDERS:
        return "Public email provider"

    # 3. Compare company name with domain components
    domain_labels = sender_domain.split(".")[:-1]

    domain_tokens = []

    for label in domain_labels:
        domain_tokens.extend(
            re.split(r"[-_]", label)
        )

    for token in domain_tokens:
        token = re.sub(r"[^a-z0-9]", "", token)

        if len(token) < 4 or not company_key:
            continue

        similarity = SequenceMatcher(
            None,
            company_key,
            token
        ).ratio()

        if token == company_key or similarity >= 0.78:
            return "Possible lookalike domain"

    # 4. Unrelated or third-party domain
    return "Unverified external domain"



def verify_company_domain(
    company_name="",
    official_domain="",
    sender_email="",
    source="manual",
):
    """Compare recruiter email domain with the company's listed domain."""

    sender_domain = _domain(sender_email)

    official = (
        (official_domain or "")
        .strip()
        .lower()
        .replace("https://", "")
        .replace("http://", "")
        .split("/")[0]
    )

    if official.startswith("www."):
        official = official[4:]

    warning_type = "Not assessed"
    risk_level = "Needs review"
    reasons = []
    advice = []

    # --------------------------------------------------
    # CASE 1: No information provided
    # --------------------------------------------------

    if not company_name and not official and not sender_email:
        return {
            "status": "Insufficient information",
            "message": (
                "Enter a company name, official domain, "
                "or sender email."
            ),
            "sender_domain": sender_domain,
            "official_domain": official,
            "match": None,
            "warning_type": "Not assessed",
            "risk_level": "Not assessed",
            "reasons": [],
            "advice": [
                "Provide company and recruiter information "
                "to perform domain verification."
            ],
        }

    # --------------------------------------------------
    # CASE 2: Recruiter email not provided
    # --------------------------------------------------

    if not (sender_email or "").strip():

        if official:
            message = (
                "The company comparison domain is available, "
                "but recruiter domain verification could not "
                "be performed because no recruiter email "
                "was provided."
            )

            advice = [
                "Obtain the recruiter's email address.",
                "Compare the recruiter email domain with "
                "the company's official website domain.",
            ]

        else:
            message = (
                "No recruiter email or company website domain "
                "was available for comparison."
            )

            advice = [
                "Obtain the recruiter's email address.",
                "Find the company's official website independently.",
            ]

        return {
            "status": "Not assessed",
            "match": None,
            "sender_domain": sender_domain,
            "official_domain": official,
            "message": message,
            "warning_type": "Recruiter email not provided",
            "risk_level": "Not assessed",
            "reasons": [
                "Recruiter domain verification could not be "
                "performed because no email was provided."
            ],
            "advice": advice,
        }

    # --------------------------------------------------
    # CASE 3: Invalid or unavailable recruiter domain
    # --------------------------------------------------

    if not sender_domain:
        return {
            "status": "Manual verification required",
            "match": None,
            "sender_domain": sender_domain,
            "official_domain": official,
            "message": (
                "A valid recruiter email domain could not "
                "be extracted from the provided email address."
            ),
            "warning_type": "Invalid recruiter email",
            "risk_level": "Needs review",
            "reasons": [
                "The provided email address does not contain "
                "a usable recruiter domain."
            ],
            "advice": [
                "Check the recruiter email address for errors.",
                "Verify the recruiter through official company "
                "contact channels.",
            ],
        }

    # --------------------------------------------------
    # CASE 4: Company domain unavailable
    # --------------------------------------------------

    if not official:
        return {
            "status": "Manual verification required",
            "match": None,
            "sender_domain": sender_domain,
            "official_domain": official,
            "message": (
                "The recruiter email domain was identified, "
                "but no company website domain was available "
                "for comparison."
            ),
            "warning_type": "Insufficient domain information",
            "risk_level": "Needs review",
            "reasons": [
                "The recruiter domain could not be compared "
                "with an official company domain."
            ],
            "advice": [
                "Find the company's official website independently.",
                "Compare its domain with the recruiter email address.",
            ],
        }

    # --------------------------------------------------
    # CASE 5: Both domains available
    # --------------------------------------------------

    match = (
        sender_domain == official
        or sender_domain.endswith("." + official)
    )

    warning_type = classify_recruiter_domain(
        company_name,
        sender_domain,
        official,
    )

    # Official domain match

    if warning_type == "Official domain match":

        risk_level = "Lower apparent risk"

        reasons.append(
            "The recruiter email domain matches "
            "the company comparison domain."
        )

        message = (
            "The recruiter email domain matches the company "
            "comparison domain. However, this does not prove "
            "the individual recruiter is authentic."
        )

    # Public email provider

    elif warning_type == "Public email provider":

        risk_level = "Needs review"

        reasons.append(
            f"The recruiter is using a public email provider "
            f"({sender_domain}) instead of the company "
            "comparison domain."
        )

        message = (
            "The recruiter is using a public email provider "
            "rather than the company comparison domain. "
            "Verify the recruiter independently."
        )

    # Possible lookalike domain

    elif warning_type == "Possible lookalike domain":

        risk_level = "High risk"

        reasons.append(
            "The sender domain resembles the company name "
            "but does not match the company comparison domain."
        )

        message = (
            "The sender domain may be impersonating the company. "
            "Verify it through the company's official website "
            "before responding."
        )

    # Other domain mismatch

    else:

        risk_level = "Needs review"

        reasons.append(
            "The recruiter email domain does not match "
            "the company comparison domain."
        )

        message = (
            "The recruiter email domain does not match "
            "the company comparison domain. Verify the recruiter "
            "through the company's official contact or careers page."
        )

    # Additional unusual number pattern check

    if re.search(r"\d{3,}", sender_domain):
        reasons.append(
            "The sender domain contains an unusual number pattern."
        )

    # Domain comparison status

    if source == "wikidata":

        if match:
            status = (
                "Recruiter domain matches Wikidata website domain"
            )
        else:
            status = (
                "Recruiter domain does not match Wikidata website domain"
            )

    else:

        if match:
            status = "Domain matches manually supplied value"
        else:
            status = "Domain mismatch"

    # Safety recommendations

    advice.extend([
        "Verify the recruiter using the company's official website.",
        "Do not pay registration fees or share OTPs, passwords, "
        "or bank details.",
        "Check SPF, DKIM and DMARC results in the original email "
        "headers if available.",
    ])

    # Final domain verification result

    return {
        "status": status,
        "match": match,
        "sender_domain": sender_domain,
        "official_domain": official,
        "message": message,
        "warning_type": warning_type,
        "risk_level": risk_level,
        "reasons": reasons,
        "advice": advice,
    }

def lookup_company_official_website(company_name):
    """
    Look up a company's publicly listed website using Wikidata.
    This is a supporting source, not proof of company ownership.
    """
    if not company_name or not company_name.strip():
        return {
            "status": "Company name missing",
            "official_website": None,
            "official_domain": None,
            "message": "Enter a company name to perform lookup."
        }

    headers = {
        "User-Agent": "JobShieldAI/1.0 (company verification project)"
    }

    try:
        # Search for the company
        search_response = requests.get(
            "https://www.wikidata.org/w/api.php",
            params={
                "action": "wbsearchentities",
                "search": company_name.strip(),
                "language": "en",
                "format": "json",
                "type": "item",
                "limit": 10
            },
            headers=headers,
            timeout=10
        )
        search_response.raise_for_status()

        results = search_response.json().get("search", [])
        normalized_name = company_name.strip().casefold()

        # Find matching company records
        candidates = [
            item for item in results
            if (
                item.get("label", "").strip().casefold()
                == normalized_name
                or item.get("label", "").strip().casefold().startswith(
                    normalized_name
                )
            )
            and any(
                word in item.get("description", "").casefold()
                for word in [
                    "company",
                    "multinational",
                    "technology",
                    "business",
                    "corporation"
                ]
            )
        ]

        if not candidates:
            return {
                "status": "Company not confidently identified",
                "official_website": None,
                "official_domain": None,
                "message": (
                    "No suitable company record found. "
                    "Use manual verification."
                )
            }

        # Check multiple matching records for a website
        selected_entity = None
        selected_claims = None

        for candidate in candidates:
            entity_id = candidate["id"]

            entity_response = requests.get(
                "https://www.wikidata.org/w/api.php",
                params={
                    "action": "wbgetentities",
                    "ids": entity_id,
                    "props": "claims",
                    "format": "json"
                },
                headers=headers,
                timeout=10
            )
            entity_response.raise_for_status()

            entity = (
                entity_response.json()
                .get("entities", {})
                .get(entity_id, {})
            )

            claims = entity.get("claims", {})
            website_claims = claims.get("P856", [])

            if website_claims:
                selected_entity = candidate
                selected_claims = website_claims
                break

        if not selected_entity:
            return {
                "status": "Website not listed",
                "official_website": None,
                "official_domain": None,
                "message": (
                    "No suitable matching Wikidata company record "
                    "lists a website. Use manual verification."
                )
            }

        entity_id = selected_entity["id"]
        website = selected_claims[0]["mainsnak"]["datavalue"]["value"]

        if not website.startswith(("https://", "http://")):
            website = "https://" + website

        from urllib.parse import urlparse

        domain = urlparse(website).hostname

        if not domain:
            raise ValueError("Invalid website returned by Wikidata")

        domain = domain.lower()

        if domain.startswith("www."):
            domain = domain[4:]

        return {
            "status": "Website found in Wikidata",
            "official_website": website,
            "official_domain": domain,
            "entity_id": entity_id,
            "message": (
                "A company website was found in Wikidata. "
                "Independently confirm that it belongs to the company."
            )
        }

    except requests.RequestException:
        return {
            "status": "Online lookup unavailable",
            "official_website": None,
            "official_domain": None,
            "message": (
                "Could not connect to Wikidata. Use manual verification."
            )
        }

    except (KeyError, ValueError, TypeError):
        return {
            "status": "Lookup could not be completed",
            "official_website": None,
            "official_domain": None,
            "message": "Use manual verification to confirm the company."
        }

# --------------------------------------------------
# FILE TEXT EXTRACTION + OCR
# --------------------------------------------------

def extract_text_from_file(path):
    """
    Extract text from TXT, DOCX, and PDF files.
    Use Tesseract OCR for images and scanned/image-only PDFs.
    """
    path = Path(path)
    suffix = path.suffix.lower()

    # Plain text
    if suffix == ".txt":
        return path.read_text(
            encoding="utf-8",
            errors="ignore",
        )

    # Word documents
    if suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError(
                "DOCX support requires python-docx. Run: "
                "python -m pip install python-docx"
            ) from exc

        document = Document(str(path))

        return "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

    # PDF: try embedded text first, then OCR scanned pages
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError(
                "PDF support requires pypdf. Run: "
                "python -m pip install pypdf"
            ) from exc

        text = "\n".join(
            page.extract_text() or ""
            for page in PdfReader(str(path)).pages
        ).strip()

        if text:
            return text

        # No embedded text: OCR the rendered PDF pages.
        try:
            import fitz
            import pytesseract
            from PIL import Image
        except ImportError as exc:
            raise RuntimeError(
                "OCR for scanned PDFs requires PyMuPDF, Pillow, "
                "and pytesseract. Run: "
                "python -m pip install PyMuPDF Pillow pytesseract"
            ) from exc

        extracted_pages = []

        with fitz.open(str(path)) as pdf:
            for page in pdf:
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(2, 2),
                    alpha=False,
                )

                image = Image.frombytes(
                    "RGB",
                    (pix.width, pix.height),
                    pix.samples,
                )

                extracted_pages.append(
                    pytesseract.image_to_string(image)
                )

        return "\n".join(extracted_pages).strip()

    # Image files
    if suffix in {
        ".png", ".jpg", ".jpeg",
        ".bmp", ".tif", ".tiff",
    }:
        try:
            from PIL import Image
            import pytesseract
        except ImportError as exc:
            raise RuntimeError(
                "Image OCR requires Pillow and pytesseract. Run: "
                "python -m pip install Pillow pytesseract"
            ) from exc

        with Image.open(path) as image:
            return pytesseract.image_to_string(image)

    raise RuntimeError(
        "Unsupported file type. Upload a TXT, PDF, DOCX, PNG, "
        "JPG, JPEG, BMP, TIF, or TIFF file."
    )
def explain_ml_prediction(model, text, top_n=5):
    """
    Explain predictions from a TF-IDF and
    Logistic Regression pipeline.
    """

    explanation = {
        "fraud_features": [],
        "genuine_features": [],
        "available": False
    }

    try:
        vectorizer = model.steps[0][1]
        classifier = model.steps[-1][1]

        features = vectorizer.get_feature_names_out()
        transformed = model[:-1].transform([text])

        if len(classifier.classes_) != 2:
            return explanation

        coefficients = classifier.coef_[0]

        # Ensure positive contributions represent fraud.
        if classifier.classes_[1] != 1:
            if classifier.classes_[0] == 1:
                coefficients = -coefficients
            else:
                return explanation

        row = transformed.tocsr()

        contributions = []

        for index, value in zip(row.indices, row.data):

            contribution = float(
                value * coefficients[index]
            )

            contributions.append({
                "feature": str(features[index]),
                "contribution": round(contribution, 6)
            })

        fraud_features = [
            item for item in contributions
            if item["contribution"] > 0
        ]

        genuine_features = [
            item for item in contributions
            if item["contribution"] < 0
        ]

        fraud_features.sort(
            key=lambda item: item["contribution"],
            reverse=True
        )

        genuine_features.sort(
            key=lambda item: item["contribution"]
        )

        explanation["fraud_features"] = (
            fraud_features[:top_n]
        )

        explanation["genuine_features"] = (
            genuine_features[:top_n]
        )

        explanation["available"] = True

    except Exception:
        explanation["available"] = False

    return explanation
def detect_communication_patterns(message):

    import re

    patterns = {
        "Urgency-based language": {
            "phrases": [
                "respond immediately",
                "act now",
                "reply immediately",
                "act quickly",
                "respond now",
                "urgent response"
            ],
            "reason": (
                "Pressures candidates to respond "
                "without proper verification."
            )
        },

        "Pressure tactics": {
            "phrases": [
                "limited opportunity",
                "limited slots",
                "last chance",
                "limited time",
                "offer expires",
                "confirm immediately"
            ],
            "reason": (
                "Creates artificial pressure to "
                "accept the recruitment offer."
            )
        },

        "Unrealistic employment promises": {
            "phrases": [
                "guaranteed placement",
                "guaranteed job",
                "guaranteed employment",
                "100% placement"
            ],
            "reason": (
                "Promises employment without "
                "a reliable selection process."
            )
        },

        "Suspicious selection process": {
            "phrases": [
                "without any interview",
                "without interview",
                "no interview required",
                "no interview",
                "direct selection"
            ],
            "reason": (
                "May indicate an unusual or "
                "unverified recruitment process."
            )
        },

        "Suspicious payment request": {
            "phrases": [
                "pay immediately",
                "pay now",
                "pay a registration fee",
                "pay the registration fee",
                "pay a security deposit",
                "transfer the money"
            ],
            "reason": (
                "Requests payment during "
                "the recruitment process."
            )
        },

        "Sensitive information request": {
            "phrases": [
                "send your otp",
                "share your otp",
                "provide your otp",
                "send your bank details",
                "share your bank details",
                "provide your password"
            ],
            "reason": (
                "Requests sensitive personal "
                "or financial information."
            )
        }
    }

    findings = []

    for category, details in patterns.items():

        detected = []

        for phrase in details["phrases"]:

            matches = re.finditer(
                r"\b" + re.escape(phrase) + r"\b",
                message,
                flags=re.IGNORECASE
            )

            for match in matches:

                prefix = message[
                    max(0, match.start() - 50):
                    match.start()
                ].lower()

                # Basic negation handling.
                if re.search(
                    r"\b(?:never|do not|don't|"
                    r"should not|must not)\s*$",
                    prefix
                ):
                    continue

                actual_phrase = match.group(0)

                if actual_phrase not in detected:
                    detected.append(actual_phrase)

        if detected:
            findings.append({
                "category": category,
                "phrases": detected,
                "reason": details["reason"]
            })

    return findings
def analyze_communication(message):
    """
    Analyze recruiter communication using ML
    and explainable communication screening.
    """

    model = load_communication_model()

    empty_explanation = {
        "fraud_features": [],
        "genuine_features": [],
        "available": False
    }

    if model is None:
        return {
            "status": "Model unavailable",
            "prediction": "Not assessed",
            "fraud_probability": None,
            "message": (
                "Communication model could not be loaded."
            ),
            "findings": [],
            "explanation": empty_explanation
        }

    if not message or not message.strip():
        return {
            "status": "No message provided",
            "prediction": "Not assessed",
            "fraud_probability": None,
            "message": (
                "Enter a recruiter message for analysis."
            ),
            "findings": [],
            "explanation": empty_explanation
        }

    prediction = int(model.predict([message])[0])

    probabilities = model.predict_proba([message])[0]

    fraud_index = list(model.classes_).index(1)

    fraud_probability = (
        float(probabilities[fraud_index]) * 100
    )

    result = (
        "Fraudulent" if prediction == 1 else "Genuine"
    )

    # Detect suspicious communication phrases.
    findings = detect_communication_patterns(message)

    # Explain actual ML feature contributions.
    explanation = explain_ml_prediction(model, message)

    return {
        "status": "Analysis completed",
        "prediction": result,
        "fraud_probability": round(
            fraud_probability, 2
        ),
        "message": (
            "Communication message analyzed successfully."
        ),
        "findings": findings,
        "explanation": explanation
    }
# --------------------------------------------------
# DEMONSTRATION METRICS
# --------------------------------------------------

def evaluate_demo_rules():
    """
    Calculate metrics on toy examples for demonstration only.
    These examples are not a validated model benchmark.
    """
    examples = [
        ("Please pay a registration fee to secure your internship", 1),
        ("Congratulations, send OTP and bank details to process your offer", 1),
        ("Your interview is scheduled for Tuesday; see the official careers portal", 0),
        ("Please review the attached job description and apply through our company site", 0),
        ("Pay a refundable security deposit today for guaranteed placement", 1),
        ("Thank you for applying. Our recruiter will contact you after review", 0),
    ]

    predictions = [
        1 if analyze_offer(text)["score"] >= 30 else 0
        for text, _ in examples
    ]

    truth = [label for _, label in examples]

    tp = sum(
        p == 1 and y == 1
        for p, y in zip(predictions, truth)
    )
    tn = sum(
        p == 0 and y == 0
        for p, y in zip(predictions, truth)
    )
    fp = sum(
        p == 1 and y == 0
        for p, y in zip(predictions, truth)
    )
    fn = sum(
        p == 0 and y == 1
        for p, y in zip(predictions, truth)
    )

    n = len(examples)

    return {
        "n": n,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": round((tp + tn) / n, 3),
        "precision": round(tp / (tp + fp), 3) if tp + fp else 0,
        "recall": round(tp / (tp + fn), 3) if tp + fn else 0,
        "f1": (
            round(
                2 * tp / (2 * tp + fp + fn),
                3,
            )
            if 2 * tp + fp + fn
            else 0
        ),
        "note": (
            "Toy demonstration examples only. These figures are not a "
            "validated benchmark and do not measure real-world performance."
        ),
    }
def analyze_email_headers(message):
    """Inspect headers from an uploaded EML message."""

    import re
    from email.utils import parseaddr

    from_email = parseaddr(
        str(message.get("From", ""))
    )[1]

    reply_to = parseaddr(
        str(message.get("Reply-To", ""))
    )[1]

    return_path = parseaddr(
        str(message.get("Return-Path", ""))
    )[1]

    def get_domain(address):
        if "@" in address:
            return address.rsplit("@", 1)[1].lower()
        return ""

    from_domain = get_domain(from_email)
    reply_domain = get_domain(reply_to)

    authentication_headers = message.get_all(
        "Authentication-Results", []
    )

    auth_results = {}

    for method in ["spf", "dkim", "dmarc"]:

        values = []

        for header in authentication_headers:
            matches = re.findall(
                rf"\b{method}\s*=\s*([a-zA-Z0-9_-]+)",
                str(header),
                flags=re.IGNORECASE,
            )

            values.extend(
                value.lower() for value in matches
            )

        values = list(dict.fromkeys(values))

        auth_results[method] = (
            ", ".join(values)
            if values
            else "Not available"
        )

    warnings = []
    advice = []

    # Check missing sender information

    if not from_email:
        warnings.append(
            "No usable From email address was found."
        )

    # Check different Reply-To domain

    if (
        from_domain
        and reply_domain
        and from_domain != reply_domain
    ):
        warnings.append(
            "The Reply-To domain differs from "
            "the displayed sender domain."
        )

        advice.append(
            "Verify the reply address independently "
            "before responding."
        )

    # Check reported authentication failures

    for method, result in auth_results.items():

        reported_values = result.split(", ")

        if any(
            value in ["fail", "softfail", "permerror"]
            for value in reported_values
        ):
            warnings.append(
                f"{method.upper()} reports a failure "
                "or authentication error in the supplied headers."
            )

    # Check missing authentication results

    if all(
        result == "Not available"
        for result in auth_results.values()
    ):
        advice.append(
            "Authentication results are unavailable. "
            "Obtain the original email from your mail provider."
        )

    # General safety advice

    advice.extend([
        "Confirm authentication results using your "
        "original email provider.",

        "Verify the recruiter through the company's "
        "official contact channels.",
    ])

    if warnings:
        status = "Needs review"
    else:
        status = "No header warning detected"

    return {
        "status": status,
        "from_email": from_email or "Not available",
        "reply_to": reply_to or "Not available",
        "return_path": return_path or "Not available",
        "from_domain": from_domain or "Not available",

        "message_id": str(
            message.get("Message-ID", "Not available")
        ),

        "spf": auth_results["spf"],
        "dkim": auth_results["dkim"],
        "dmarc": auth_results["dmarc"],

        "received_count": len(
            message.get_all("Received", [])
        ),

        "warnings": warnings,
        "advice": advice,

        "verification": "Not independently verified",

        "note": (
            "Authentication results are extracted from "
            "the supplied email headers. These headers "
            "may be incomplete or manipulated. Reported "
            "authentication passes do not establish "
            "recruiter authenticity."
        ),
    }