
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "dataset" / "emscad_cleaned.csv"

df = pd.read_csv(DATA_PATH).fillna("")

text_columns = [
    "title",
    "description",
    "requirements",
    "company_profile",
    "benefits"
]

available_columns = [
    col for col in text_columns if col in df.columns
]

df["combined_text"] = df[available_columns].astype(str).agg(
    " ".join, axis=1
)

keywords = [
    "security deposit",
    "bank details",
    "otp",
    "registration fee",
    "sensitive information"
]

for keyword in keywords:

    matches = df[
        df["combined_text"].str.contains(
            keyword,
            case=False,
            regex=False,
            na=False
        )
    ]

    print("\n" + "=" * 70)
    print("KEYWORD:", keyword)
    print("=" * 70)

    if matches.empty:
        print("No matching examples found.")
        continue

    for index, row in matches.iterrows():

        label = (
            "FRAUDULENT"
            if row["fraudulent"] == 1
            else "GENUINE"
        )

        print("\nLabel:", label)
        print("Title:", str(row.get("title", ""))[:200])
        print("Description:")
        print(str(row.get("description", ""))[:700])
        print("-" * 50)

print("\nINSPECTION COMPLETED")
