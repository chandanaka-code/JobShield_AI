
from pathlib import Path
import joblib

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "models" / "message_spam_model.joblib"

model = None


def load_message_model():
    global model

    if model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Message spam model not found: {MODEL_PATH}"
            )

        model = joblib.load(MODEL_PATH)

    return model


def analyze_message(text):
    text = (text or "").strip()

    if not text:
        raise ValueError("Please enter a message to analyze.")

    classifier = load_message_model()

    prediction = int(classifier.predict([text])[0])
    probabilities = classifier.predict_proba([text])[0]

    spam_score = round(float(probabilities[1]) * 100, 2)

    return {
        "message": text,
        "prediction": "SPAM" if prediction == 1 else "HAM",
        "spam_score": spam_score,
        "level": (
            "High suspicion" if spam_score >= 70
            else "Needs attention" if spam_score >= 40
            else "Low suspicion"
        ),
    }
