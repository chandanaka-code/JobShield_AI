
import os
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

# Load communication dataset
DATASET_PATH = "dataset/communication_fraud.csv"

df = pd.read_csv(DATASET_PATH)

# Validate dataset
required_columns = {"message", "label"}

if not required_columns.issubset(df.columns):
    raise ValueError("CSV must contain message and label columns.")

df = df.dropna(subset=["message", "label"])
df["message"] = df["message"].astype(str)
df["label"] = df["label"].str.strip().str.lower()

if set(df["label"].unique()) != {"genuine", "fraudulent"}:
    raise ValueError("Labels must be genuine and fraudulent.")

# Convert labels to numbers
df["label"] = df["label"].map({
    "genuine": 0,
    "fraudulent": 1
})

# Split data
X_train, X_test, y_train, y_test = train_test_split(
    df["message"],
    df["label"],
    test_size=0.25,
    random_state=42,
    stratify=df["label"]
)

# Build communication detection pipeline
model = Pipeline([
    ("tfidf", TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
        max_features=5000,
        sublinear_tf=True
    )),
    ("classifier", LogisticRegression(
        class_weight="balanced",
        max_iter=1000,
        random_state=42
    ))
])

# Train model
print("Training Communication Fraud Detection Model...")

model.fit(X_train, y_train)

# Evaluate model
predictions = model.predict(X_test)

print("\nAccuracy:", round(
    accuracy_score(y_test, predictions) * 100, 2
), "%")

print("\nClassification Report:")
print(classification_report(
    y_test,
    predictions,
    labels=[0, 1],
    target_names=["Genuine", "Fraudulent"],
    zero_division=0
))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, predictions, labels=[0, 1]))

# Save separate model
os.makedirs("models", exist_ok=True)

joblib.dump(
    model,
    "models/communication_fraud_model.joblib"
)

print("\nCommunication model saved successfully!")
print("Location: models/communication_fraud_model.joblib")
