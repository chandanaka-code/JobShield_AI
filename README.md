# 🛡️ JobShield AI

### Verify the Offer. Protect Your Future.

![Python](https://img.shields.io/badge/Python-3.x-blue)
![Flask](https://img.shields.io/badge/Framework-Flask-green)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Scikit--learn-orange)
![OCR](https://img.shields.io/badge/OCR-Tesseract-red)
![Status](https://img.shields.io/badge/Status-Implemented-brightgreen)

## 📌 Project Title

**AI-Based Detection of Fake Internship Offers Using Job Descriptions and Communication Patterns**

## 📖 Project Overview

JobShield AI is an AI-assisted recruitment safety screening platform designed to help students, fresh graduates and job seekers identify potentially fraudulent internship and employment offers.

The application combines machine learning, rule-based fraud detection, recruiter email analysis, company website verification and Optical Character Recognition (OCR) to generate explainable risk assessment reports.

Users can submit job descriptions, recruiter messages, email addresses and supporting documents to identify suspicious recruitment patterns and receive personalized safety recommendations.

## 🎯 Problem Statement

With the increasing popularity of online recruitment platforms, students and job seekers are frequently exposed to fraudulent internship and employment offers.

Recruitment scammers may use fake company identities, misleading job descriptions, registration fee requests, suspicious email domains and requests for sensitive personal information.

JobShield AI addresses this problem by providing a centralized platform for identifying potential recruitment fraud before applicants share sensitive information or make payments.

## 🚀 Objectives

- Detect potentially fraudulent job and internship offers using machine learning.
- Analyze suspicious recruiter communication patterns.
- Identify payment requests, OTP requests and sensitive information requests.
- Detect suspicious and lookalike recruiter email domains.
- Retrieve company website information using Wikidata.
- Extract text from uploaded documents and images using OCR.
- Generate explainable risk assessment reports.
- Provide safety recommendations and company-based career search links.

## ✨ Key Features

### 1. Intelligent Job Offer Detection

- Machine learning-based job description classification.
- TF-IDF text feature extraction.
- Logistic Regression classification.
- Rule-based fraud warning detection.
- Hybrid content risk assessment.

### 2. Communication Fraud Detection

- Independent recruiter message analysis.
- Classification of genuine-like and fraudulent communication patterns.
- Detection of suspicious recruitment messages.
- Separate communication model fraud score.

### 3. Recruiter Email Analysis

- Email address and domain extraction.
- Public email provider detection.
- Suspicious domain identification.
- Lookalike domain detection.
- Official company domain comparison.
- Recruiter email risk assessment.

### 4. Company Verification

- Automatic company name extraction from job descriptions.
- Company website lookup using Wikidata.
- Comparison of recruiter email domains with company website domains.
- Company verification findings and safety recommendations.

### 5. Document Upload and OCR

The application implements text extraction for multiple input formats:

| Input format | Processing method |
|---|---|
| Direct text | Text analysis |
| TXT | Text extraction |
| PDF | pypdf |
| DOCX | python-docx |
| PNG | Tesseract OCR |
| JPG/JPEG | Tesseract OCR |
| Scanned PDF | PyMuPDF and Tesseract OCR |

PNG and scanned PDF processing have been successfully tested. Final regression testing of other formats is recommended.

### 6. Explainable Risk Assessment

The system generates a detailed safety report containing:

- Overall risk score.
- Job description ML prediction.
- Communication ML prediction.
- Detected warning signals.
- Detailed analysis findings.
- Company verification results.
- Recruiter email risk assessment.
- Recommended safety actions.

### 7. Spam Check

A dedicated module for screening suspicious recruiter messages and identifying potential spam or fraudulent communication.

### 8. Job Opportunity Recommendations

The application generates company-specific career search links based on the detected company name.

These links help users explore alternative opportunities and independently verify vacancies.

### 9. Analysis History

- Stores previous analysis results locally.
- Allows users to review earlier risk assessment reports.
- Provides a history management interface.

### 10. Model Evaluation

Displays machine learning evaluation information and rule-based demonstration results to help users understand the system's performance and limitations.

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[User Input] --> B[Input Processing]

    A1[Job Description] --> A
    A2[Recruiter Communication] --> A
    A3[Recruiter Email] --> A
    A4[Uploaded Documents] --> A

    B --> C[Text Extraction and OCR]

    C --> D[Job Description ML Model]
    C --> E[Rule-Based Fraud Detection]
    C --> F[Communication ML Model]
    C --> G[Company Name Extraction]

    G --> H[Wikidata Website Lookup]
    H --> I[Recruiter Domain Verification]
    A3 --> I

    D --> J[Hybrid Content Risk Assessment]
    E --> J

    J --> K[Overall Risk Assessment]
    I --> K

    K --> L[Offer Safety Report]
    F --> L
    H --> L

    L --> M[Safety Recommendations]
    L --> N[Analysis History]
    L --> O[Company-Based Career Search]
```

## 🛠️ Technology Stack

| Category | Technology |
|---|---|
| Programming language | Python |
| Backend framework | Flask |
| Frontend | HTML, CSS, JavaScript |
| Machine learning | Scikit-learn |
| Classification algorithm | Logistic Regression |
| Feature extraction | TF-IDF |
| Data processing | Pandas, NumPy |
| Model serialization | Joblib |
| PDF processing | pypdf, PyMuPDF |
| Word document processing | python-docx |
| Image processing | Pillow |
| Optical Character Recognition | Tesseract OCR, pytesseract |
| Company website lookup | Wikidata API |
| Data visualization | Matplotlib |
| Version control | Git and GitHub |
| Deployment configuration | Docker |

## 📊 Datasets

### Employment Scam Aegean Dataset (EMSCAD)

The primary job fraud classification model is trained using the Employment Scam Aegean Dataset.

| Category | Records |
|---|---:|
| Genuine job postings | 17,014 |
| Fraudulent job postings | 866 |
| Total records | 17,880 |

The dataset contains genuine and fraudulent employment advertisements used to train the job description classification model.

### Communication Fraud Dataset

A manually prepared prototype dataset containing genuine and fraudulent recruitment communication samples.

| Category | Records |
|---|---:|
| Genuine messages | 10 |
| Fraudulent messages | 10 |
| Total records | 20 |

Further dataset expansion and independent validation are planned to improve communication fraud detection reliability.

### Additional Datasets

The repository also contains supplementary recruitment, internship and scam-related datasets for experimentation and model development.

## 🧠 Machine Learning Methodology

### Data Preprocessing

- Handling missing values.
- Preparing text features.
- Preparing classification labels.
- Splitting data into training and testing sets.

### Feature Extraction

TF-IDF (Term Frequency-Inverse Document Frequency) converts textual job descriptions and recruiter messages into numerical feature vectors.

### Classification

Logistic Regression is used to classify text into genuine and fraudulent categories.

### Hybrid Fraud Detection

The application combines machine learning predictions with rule-based warning indicators and recruiter email risk assessment.

This approach provides explainable screening results even when an individual machine learning model misclassifies a suspicious offer.

## 📈 Model Performance

### Job Description Classification Model

Reported evaluation results for the EMSCAD-trained model:

| Evaluation metric | Result |
|---|---:|
| Accuracy | Approximately 99% |
| Fraud class precision | 94% |
| Fraud class recall | 88% |
| Fraud class F1-score | 91% |

### Confusion Matrix

| Actual / Predicted | Genuine | Fraudulent |
|---|---:|---:|
| Genuine | 3393 | 10 |
| Fraudulent | 20 | 153 |

![EMSCAD Confusion Matrix](confusion_matrix_emscad.png)

These results represent performance on the reported dataset test split and do not guarantee equivalent performance on unseen real-world recruitment offers.

### Communication Classification Model

| Evaluation metric | Result |
|---|---:|
| Prototype dataset size | 20 |
| Test samples | 5 |
| Prototype test accuracy | 80% |

The communication model is an experimental prototype. Its small evaluation dataset is insufficient to establish reliable real-world performance.

## ⚠️ Fraud Detection Parameters

JobShield AI screens for warning indicators such as:

- Registration and processing fee requests.
- Training fee and security deposit requests.
- Employment-related payment demands.
- OTP requests.
- Bank account and sensitive information requests.
- Guaranteed placement claims.
- Selection without an interview.
- Suspicious urgency.
- Public recruiter email providers.
- Lookalike company domains.
- Recruiter and company domain mismatches.

Individual warning indicators do not necessarily establish fraud. Findings should be interpreted together with independent verification.

## 📋 Risk Classification

| Overall risk score | Classification |
|---|---|
| 0–29 | Lower Apparent Risk |
| 30–59 | Needs Review |
| 60–100 | High Risk |

The overall risk score combines content screening and recruiter email assessment, including safety overrides for high-risk findings.

Communication model predictions are currently displayed independently and do not directly modify the overall risk score.

Risk scores are screening indicators, not calibrated probabilities of fraud.

## 📁 Project Structure

```text
JobShield_AI/
│
├── app.py
├── detector.py
├── message_detector.py
├── job_recommender.py
│
├── train_model.py
├── train_communication_model.py
├── train_message_model.py
├── evaluate.py
├── inspect_dataset.py
│
├── test_detector.py
├── test_domain.py
├── test_communication_model.py
│
├── dataset/
│   ├── emscad.csv
│   ├── emscad_cleaned.csv
│   ├── communication_fraud.csv
│   ├── india_scam_ham.csv
│   └── internship.csv
│
├── models/
│   ├── job_fraud_model.joblib
│   ├── communication_fraud_model.joblib
│   ├── message_spam_model.joblib
│   └── evaluation_metrics.json
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── report.html
│   ├── company.html
│   ├── message.html
│   ├── history.html
│   └── evaluation.html
│
├── static/
│   └── style.css
│
├── data/
├── confusion_matrix_emscad.png
├── requirements.txt
├── Dockerfile
├── .gitignore
└── README.md
```

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.11 or later with compatible dependencies.
- Git.
- Tesseract OCR for image and scanned PDF processing.
- Internet connection for Wikidata company website lookup.

### Step 1: Clone the Repository

```bash
git clone https://github.com/chandanaka-code/JobShield_AI.git
cd JobShield_AI
```

### Step 2: Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

For Linux or macOS:

```bash
source .venv/bin/activate
```

### Step 3: Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Additional OCR and document processing dependencies, if not already installed:

```bash
python -m pip install pytesseract Pillow pypdf PyMuPDF python-docx
```

### Step 4: Configure Tesseract OCR

Install Tesseract OCR separately.

For Windows, refer to the [Tesseract Windows installation guide](https://github.com/UB-Mannheim/tesseract/wiki).

The current Windows configuration uses the following executable path in `detector.py`:

```python
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

Adjust the path according to your installation.

For Ubuntu or Debian-based Linux systems:

```bash
sudo apt update
sudo apt install tesseract-ocr
```

When running on Linux, remove or conditionally configure the Windows-specific executable path.

### Step 5: Run the Application

```bash
python app.py
```

### Step 6: Open the Application

Visit:

http://127.0.0.1:5000

## 💻 How to Use

1. Open the JobShield AI dashboard.
2. Enter a job description or recruiter communication.
3. Optionally provide the company name and recruiter email address.
4. Alternatively, upload a supported document or image.
5. Click Analyze.
6. Review the overall risk assessment and machine learning findings.
7. Examine detected warning signals and company verification results.
8. Follow the recommended safety precautions.
9. Independently verify the offer through official company channels.

## 🧪 Functional Testing

The following results were obtained using controlled synthetic test samples.

| Test scenario | Observed result |
|---|---|
| Registration fee scam | High Risk — 60/100 |
| OTP and bank details scam | High Risk — 60/100 |
| Genuine-looking internship description | Lower Apparent Risk — 12/100 |
| Lookalike recruiter email domain | High Risk — 60/100 |
| Fraudulent PNG image | High Risk — 100/100 |
| Genuine-looking PNG image | Lower Apparent Risk — 12/100 |
| Fraudulent scanned PDF | High Risk — 100/100 |

These tests demonstrate selected application functionalities and are not a statistically representative evaluation of real-world fraud detection accuracy.

## 🔒 Privacy and Security

- Local analysis history is excluded from GitHub using `.gitignore`.
- Uploaded documents should not be committed to the repository.
- Sensitive information and authentication credentials should never be shared publicly.
- Recruiter email domain matching does not authenticate the actual sender.
- Users should independently verify SPF, DKIM and DMARC authentication results when available.
- Company website information obtained from Wikidata should be independently confirmed.

Before public deployment, appropriate authentication, access controls, CSRF protection, upload restrictions, secure storage and production server configuration should be implemented.

## 🌐 Deployment

The project source code is available on GitHub.

**GitHub Repository:**  
https://github.com/chandanaka-code/JobShield_AI

Docker configuration is included for container-basede headers in your email provider.

## 🌐 Live Demo

Experience JobShield AI online:

**[🚀 Launch JobShield AI](https://jobshield-ai-li69.onrender.com/)**

The application is deployed on Render.
