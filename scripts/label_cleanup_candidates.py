import pandas as pd
from difflib import SequenceMatcher

df = pd.read_csv("prepared_data/splits/model_manifest.csv")

# Label counts and split distribution
summary = df.groupby(["label", "split"]).size().unstack(fill_value=0)

for split in ["train", "validation", "test"]:
    if split not in summary.columns:
        summary[split] = 0

summary["total"] = summary.sum(axis=1)
summary = summary.sort_values("total")

summary.to_csv("reports/label_counts_by_split.csv")

labels = sorted(df["label"].unique())

# Generate candidate pairs only, never auto-merge
pairs = []

for i, a in enumerate(labels):
    for b in labels[i + 1:]:
        similarity = SequenceMatcher(None, a, b).ratio()
        if similarity >= 0.85:
            pairs.append({
                "label_a": a,
                "label_b": b,
                "similarity": round(similarity, 4),
                "count_a": int(summary.loc[a, "total"]),
                "count_b": int(summary.loc[b, "total"])
            })

pairs_df = pd.DataFrame(pairs).sort_values(
    "similarity", ascending=False
)

pairs_df.to_csv("reports/label_merge_candidates.csv", index=False)

# Report classes with insufficient total samples
rare = summary[summary["total"] < 20]
rare.to_csv("reports/rare_classes.csv")

print("\n--- HIGH-SIMILARITY LABEL CANDIDATES ---")
if len(pairs_df):
    print(pairs_df.to_string(index=False))
else:
    print("None")

print("\n--- RARE CLASSES (UNDER 20 TOTAL) ---")
print(rare.to_string())

print("\nSaved:")
print("reports/label_counts_by_split.csv")
print("reports/label_merge_candidates.csv")
print("reports/rare_classes.csv")

print("\nLABEL CLEANUP CANDIDATE REPORT COMPLETE")
