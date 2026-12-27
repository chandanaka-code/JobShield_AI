import warnings
from pathlib import Path

import joblib
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split

# Hide the scikit-learn version warning (results are not affected)
warnings.filterwarnings("ignore", category=UserWarning)

ROOT = Path(__file__).resolve().parent

# ---------------------------------------------------------------
# 1. Load and prepare EMSCAD exactly as in the training script
# ---------------------------------------------------------------
df = pd.read_csv(ROOT / "dataset" / "emscad.csv.csv")

text_columns = [
    c for c in ["title", "description", "requirements",
                "company_profile", "benefits"] if c in df.columns
]
df["combined_text"] = (
    df[text_columns].fillna("").astype(str)
    .agg(" ".join, axis=1).str.strip()
)
df = df[df["combined_text"].ne("")].copy()
df["fraudulent"] = pd.to_numeric(df["fraudulent"], errors="coerce")
df = df.dropna(subset=["fraudulent"])
df = df[df["fraudulent"].isin([0, 1])]
df["fraudulent"] = df["fraudulent"].astype(int)

X, y = df["combined_text"], df["fraudulent"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)

# ---------------------------------------------------------------
# 2. Load the saved model
# ---------------------------------------------------------------
model = joblib.load(ROOT / "models" / "job_fraud_model.joblib")


def report(name, y_true, y_pred):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    print(f"\n===== {name} =====")
    print("Samples:", len(y_true), "| Fraudulent:", int(sum(y_true)))
    print("TP:", tp, "TN:", tn, "FP:", fp, "FN:", fn)
    print("Accuracy :", round(accuracy_score(y_true, y_pred), 4))
    print("Precision:", round(precision_score(y_true, y_pred, zero_division=0), 4))
    print("Recall   :", round(recall_score(y_true, y_pred, zero_division=0), 4))
    print("F1-score :", round(f1_score(y_true, y_pred, zero_division=0), 4))
    print(classification_report(
        y_true, y_pred, labels=[0, 1],
        target_names=["Genuine", "Fraudulent"], zero_division=0))


def save_confusion_figure(y_true, y_pred, title, filename):
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    disp = ConfusionMatrixDisplay(cm, display_labels=["Genuine", "Fraudulent"])
    disp.plot(cmap="Blues", values_format="d")
    plt.title(title)
    for target in (ROOT / filename, Path.home() / filename):
        try:
            plt.savefig(target, dpi=300, bbox_inches="tight")
            print(f"Saved image: {target}")
            break
        except OSError as e:
            print(f"Could not save image to {target}: {e}")
    plt.close()


# ---------------------------------------------------------------
# 3. EMSCAD test set
# ---------------------------------------------------------------
pred = model.predict(X_test)
report("EMSCAD test set", y_test, pred)
save_confusion_figure(y_test, pred,
                      "Confusion matrix - EMSCAD test set",
                      "cm_emscad.png")

# ---------------------------------------------------------------
# 4. Indian offers (optional): indian_offers.csv with columns
#    text,label   (1 = fake, 0 = genuine)
# ---------------------------------------------------------------
indian = ROOT / "indian_offers.csv"
if indian.exists():
    d = pd.read_csv(indian, encoding="utf-8-sig")
    d = d.dropna(subset=["text", "label"])
    y_true = d["label"].astype(int)
    y_pred = model.predict(d["text"].astype(str))
    report("Indian offers", y_true, y_pred)

    # Show every wrongly classified offer (useful for the discussion)
    wrong = d[y_true.values != y_pred].copy()
    wrong["predicted"] = y_pred[y_true.values != y_pred]
    print(f"\nMisclassified offers: {len(wrong)}")
    for _, row in wrong.iterrows():
        print(f"- actual={int(row['label'])}, predicted={int(row['predicted'])}: "
              f"{str(row['text'])[:120]}...")
else:
    print("\nindian_offers.csv not found next to evaluate.py")