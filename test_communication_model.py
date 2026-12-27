
import joblib

model = joblib.load(
    "models/communication_fraud_model.joblib"
)

test_messages = [
    "Pay a registration fee of Rs 1500 to confirm your internship.",
    "Send your bank details and OTP to activate your offer.",
    "Your interview is scheduled for Monday at 10 AM.",
    "Please apply through our official company careers portal."
]

print("\nCOMMUNICATION FRAUD DETECTION TEST")
print("=" * 45)

for message in test_messages:
    prediction = model.predict([message])[0]
    probability = model.predict_proba([message])[0][1]

    result = "FRAUDULENT" if prediction == 1 else "GENUINE"

    print("\nMessage:", message)
    print("Prediction:", result)
    print("Fraud probability:", round(probability * 100, 2), "%")
