import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

MANIFEST = Path("prepared_data/splits/model_manifest_v3.csv")
OUT = Path("reports/class_imbalance_v3")
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(MANIFEST)

# Count samples per class across all splits
counts = df.groupby("label").size().sort_values(ascending=False)

report = counts.reset_index()
report.columns = ["label", "total_images"]

# Add split-specific counts
split_counts = df.groupby(["label", "split"]).size().unstack(fill_value=0)

for split in ["train", "validation", "test"]:
    if split in split_counts.columns:
        report[split] = report["label"].map(split_counts[split])

report["imbalance_ratio_to_max"] = (
    report["total_images"] / report["total_images"].max()
)

report = report.sort_values("total_images", ascending=True)

report.to_csv(OUT / "class_counts_ranked.csv", index=False)

# Summary statistics
sizes = counts.values

print("=" * 65)
print("LEAFLENSAI CLASS IMBALANCE ANALYSIS")
print("=" * 65)

print("Classes:", len(counts))
print("Total images:", len(df))
print("Minimum class size:", sizes.min())
print("Maximum class size:", sizes.max())
print("Mean class size:", round(sizes.mean(), 2))
print("Median class size:", round(float(pd.Series(sizes).median()), 2))
print("Imbalance ratio (max/min):", round(sizes.max() / sizes.min(), 2))

print("\nClasses below thresholds:")

for threshold in [50, 100, 250, 500]:
    subset = counts[counts < threshold]
    print(f"\nBelow {threshold} images: {len(subset)}")
    print(subset.sort_values().to_string())

print("\nTop 20 largest classes:")
print(counts.head(20).to_string())

print("\nTop 20 smallest classes:")
print(counts.tail(20).sort_values().to_string())

# Distribution plot
plt.figure(figsize=(14, 7))
plt.hist(counts.values, bins=40)
plt.xlabel("Images per class")
plt.ylabel("Number of classes")
plt.title("LeafLensAI V3 Class Distribution (204 Classes)")
plt.tight_layout()

plt.savefig(OUT / "class_distribution_histogram.png", dpi=200)
plt.close()

# Ranked bar plot
plt.figure(figsize=(16, 8))
plt.bar(range(len(counts)), counts.values)
plt.xlabel("Classes (sorted by image count)")
plt.ylabel("Images")
plt.title("LeafLensAI V3 Class Sizes")
plt.tight_layout()

plt.savefig(OUT / "class_distribution_ranked.png", dpi=200)
plt.close()

print("\nReports saved in:", OUT)
print("\nCLASS IMBALANCE ANALYSIS COMPLETE")
