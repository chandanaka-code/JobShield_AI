
from detector import analyze_sender_email

tests = [
    "hr@infosys.com",
    "hr@infosys-careers.com",
    "hr@inf0sys.com",
    "hr@gmail.com",
    "hr@techrecruiters.com"
]

for email in tests:
    result = analyze_sender_email(
        email,
        company_name="Infosys Limited",
        official_domain="infosys.com"
    )

    print("\nEmail:", email)
    print("Classification:", result["domain_classification"])
    print("Score:", result["score"])
    print("Risk:", result["level"])
    print("Reasons:", result["reasons"])
    print("------------------------")
