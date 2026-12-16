
from pathlib import Path
from collections import Counter
import pandas as pd

ROOT = Path.home() / "LeafLensAI"
SOURCE = ROOT / "reports/image_quality/exact_duplicates.csv"

df = pd.read_csv(SOURCE)

if df.empty:
    print("No exact duplicates found.")
    raise SystemExit(0)

groups = df.groupby("sha256")

pair_counts = Counter()
group_sizes = groups.size()

for _, group in groups:
    labels = sorted(set(group["class_name"].astype(str)))
    datasets = sorted(set(group["dataset"].astype(str)))

    pair = " | ".join(
        f"{row.dataset}: {row.class_name}"
        for row in group[
            ["dataset", "class_name"]
        ].drop_duplicates().itertuples(index=False)
    )

    pair_counts[pair] += 1

print("\n" + "=" * 65)
print("LEAFLENSAI DUPLICATE INVESTIGATION")
print("=" * 65)

print(f"Duplicate groups: {len(groups):,}")
print(f"Files in groups: {len(df):,}")

print("\nGroup size distribution:")
print(group_sizes.value_counts().sort_index().to_string())

print("\nTop 30 dataset/class combinations:")
for pair, count in pair_counts.most_common(30):
    print(f"{count:6,} groups | {pair}")

print("\nSample duplicate groups:")
for sha, group in list(groups)[:10]:
    print(f"\nSHA256: {sha}")
    for row in group[
        ["dataset", "class_name", "relative_path"]
    ].itertuples(index=False):
        print(f"  {row.dataset} | {row.class_name}")
        print(f"  {row.relative_path}")

