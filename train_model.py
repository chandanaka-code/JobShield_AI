
import json
import joblib
import pandas as pd

from pathlib import Path

from sklearn.model_selection import (
    train_test_split,
    GridSearchCV,
    StratifiedKFold
)

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

# -------------------------------
# 1. Project paths
# -------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "dataset" / "emscad_cleaned.csv"
MODEL_DIR = BASE_DIR / "models"

MODEL_PATH = MODEL_DIR / "job_fraud_model.joblib"
EVALUATION_PATH = MODEL_DIR / "evaluation_metrics.json"

MODEL_DIR.mkdir(parents=True, exist_ok=True)


# -------------------------------
# 2. Load dataset
# -------------------------------

print("Loading EMSCAD dataset...")

df = pd.read_csv(DATA_PATH)

required_columns = [
    "title",
    "description",
    "fraudulent"
]

for column in required_columns:
    if column not in df.columns:
        raise ValueError(
            f"Required column missing: {column}"
        )

df = df.fillna("")

text_columns = [
    "title",
    "description",
    "requirements",
    "company_profile",
    "benefits"
]

available_columns = [
    column for column in text_columns
    if column in df.columns
]

X = df[available_columns].astype(str).agg(
    " ".join,
    axis=1
)

y = df["fraudulent"].astype(int)

print("\nDataset distribution:")
print(y.value_counts())
# -------------------------------
# 3. Train-test split
# -------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

# -------------------------------
# 4. Create ML pipeline
# -------------------------------

pipeline = Pipeline([
    (
        "tfidf",
        TfidfVectorizer(
            stop_words="english",
            max_features=150000,
            ngram_range=(1, 2),
            sublinear_tf=True
        )
    ),
    (
        "classifier",
        LogisticRegression(
            class_weight="balanced",
            max_iter=1000,
            random_state=42
        )
    )
])


# -------------------------------
# 5. Hyperparameter tuning
# -------------------------------

parameters = {
    "classifier__C": [0.5, 1.0, 2.0],
    "classifier__solver": ["liblinear", "lbfgs"]
}

cv = StratifiedKFold(
    n_splits=3,
    shuffle=True,
    random_state=42
)

grid_search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameters,
    scoring="f1",
    cv=cv,
    n_jobs=-1,
    verbose=1
)

print("\nStarting hyperparameter tuning...")

grid_search.fit(X_train, y_train)

best_model = grid_search.best_estimator_

print("\nBest Parameters:")
print(grid_search.best_params_)

print("\nBest Cross-Validation F1 Score:")
print(grid_search.best_score_)


# -------------------------------
# 6. Evaluate tuned model
# -------------------------------

predictions = best_model.predict(X_test)

accuracy = accuracy_score(
    y_test,
    predictions
)

report = classification_report(
    y_test,
    predictions,
    target_names=["Genuine", "Fraudulent"],
    zero_division=0,
    output_dict=True
)

cm = confusion_matrix(
    y_test,
    predictions
)

print("\nTuned Model Classification Report:")

print(
    classification_report(
        y_test,
        predictions,
        target_names=["Genuine", "Fraudulent"],
        zero_division=0
    )
)

print("\nConfusion Matrix:")
print(cm)


# -------------------------------
# 7. Save model
# -------------------------------

joblib.dump(
    best_model,
    MODEL_PATH
)

print("\nTuned model saved successfully:")
print(MODEL_PATH)


# -------------------------------
# 8. Save evaluation results
# -------------------------------

evaluation_results = {
    "accuracy": float(accuracy),
    "classification_report": report,
    "confusion_matrix": cm.tolist(),
    "test_samples": int(len(y_test)),
    "best_parameters": grid_search.best_params_,
    "cross_validation_f1": float(grid_search.best_score_)
}

with open(
    EVALUATION_PATH,
    "w",
    encoding="utf-8"
) as file:
    json.dump(
        evaluation_results,
        file,
        indent=4
    )

print("\nEvaluation metrics saved:")
print(EVALUATION_PATH)
