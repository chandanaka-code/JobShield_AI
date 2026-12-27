
import os
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score
)

# Dataset and model paths
DATASET_PATH = "dataset/india_scam_ham.csv"
MODEL_DIR = "models"
MODEL_PATH = os.path.join(MODEL_DIR, "message_spam_model.joblib")

# Create model directory if it does not exist
os.makedirs(MODEL_DIR, exist_ok=True)

print("Loading scam message dataset...")

df = pd.read_csv(DATASET_PATH)

# Validate required columns
required_columns = {"text", "label"}

if not required_columns.issubset(df.columns):
    raise ValueError("Dataset must contain 'text' and 'label' columns.")

# Clean dataset
df = df.dropna(subset=["text", "label"]).copy()
df["text"] = df["text"].astype(str).str.strip()
df["label"] = df["label"].astype(str).str.lower().str.strip()

df = df[df["text"] != ""]
df = df[df["label"].isin(["ham", "spam"])]

# Remove exact duplicate messages
df = df.drop_duplicates(subset=["text"])

# Convert labels
df["target"] = df["label"].map({
    "ham": 0,
    "spam": 1
})

X = df["text"]
y = df["target"]

print("\nDataset distribution:")
print(df["label"].value_counts())

# Split data into training and testing sets
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

# Build TF-IDF + Logistic Regression pipeline
model = Pipeline([
    (
        "tfidf",
        TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
            max_features=30000,
            sublinear_tf=True
        )
    ),
    (
        "classifier",
        LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=42
        )
    )
])

print("\nTraining message spam detection model...")

model.fit(X_train, y_train)

# Evaluate model
predictions = model.predict(X_test)

print("\nAccuracy:")
print(f"{accuracy_score(y_test, predictions) * 100:.2f}%")

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        predictions,
        target_names=["Ham", "Spam"],
        zero_division=0
    )
)

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, predictions))

# Save trained model
joblib.dump(model, MODEL_PATH)

print("\nMessage model successfully saved at:")
print(os.path.abspath(MODEL_PATH))
