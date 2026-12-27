
from detector import analyze_offer

test_offers = [
    """
    Congratulations! You are selected for our internship.
    Pay a registration fee of Rs. 2000 immediately
    to guarantee your placement.
    """,

    """
    We invite you to apply for our Software Developer internship.
    Please submit your resume through our official careers portal.
    Shortlisted candidates will be contacted for an interview.
    """,

    """
    Work from home internship. Earn Rs. 5000 per week.
    No interview required. Send your Aadhaar number,
    bank details and OTP to receive your offer letter.
    """
]

for i, offer in enumerate(test_offers, 1):
    result = analyze_offer(offer)

    print("\n" + "=" * 50)
    print(f"TEST OFFER {i}")
    print("=" * 50)

    print("Prediction method:", result["label"])
    print("Risk score:", result["score"])
    print("Risk level:", result["level"])
    print("ML prediction:", result["ml_prediction"])
    print("ML fraud score:", result["ml_score"])
    print("Warning signals:", result["signals"])
