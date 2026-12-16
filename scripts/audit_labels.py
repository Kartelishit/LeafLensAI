import pandas as pd
from difflib import SequenceMatcher
from collections import Counter

manifest = pd.read_csv("prepared_data/splits/model_manifest.csv")

labels = sorted(manifest["label"].dropna().unique())
counts = manifest.groupby("label").size().sort_values()

print("\n" + "=" * 70)
print("LEAFLENSAI LABEL AUDIT")
print("=" * 70)

print(f"\nUnique classes: {len(labels)}")
print(f"Total records: {len(manifest)}")

print("\n--- CLASS COUNTS: LOWEST 30 ---")
print(counts.head(30).to_string())

print("\n--- SUSPICIOUSLY SIMILAR LABELS ---")

pairs = []

for i, a in enumerate(labels):
    for b in labels[i + 1:]:
        similarity = SequenceMatcher(None, a, b).ratio()
        if similarity >= 0.80:
            pairs.append((similarity, a, b))

pairs.sort(reverse=True)

for score, a, b in pairs:
    print(f"{score:.3f} | {a} | {b}")

print("\n--- LABELS BY CROP ---")
crop_counts = manifest.groupby("crop")["label"].nunique().sort_values()
print(crop_counts.to_string())

print("\nLABEL AUDIT COMPLETE")
