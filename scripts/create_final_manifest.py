import pandas as pd
from pathlib import Path

SOURCE = Path("prepared_data/splits/model_manifest_v2.csv")
OUTPUT = Path("prepared_data/splits/model_manifest_v3.csv")

df = pd.read_csv(SOURCE)

excluded_labels = [
    "cabbage_cabbage_black_rot_bing_-_copy",
    "carrot_cavity_spot",
    "tomato_two_spotted_spider_mites",
]

before = len(df)

df = df[~df["label"].isin(excluded_labels)].copy()

df.to_csv(OUTPUT, index=False)

print("=" * 60)
print("LEAFLENSAI FINAL MANIFEST V3")
print("=" * 60)

print("Output:", OUTPUT)
print("Images removed from manifest:", before - len(df))
print("Remaining images:", len(df))
print("Remaining classes:", df["label"].nunique())

print("\nExcluded classes:")
for label in excluded_labels:
    print(label)

print("\nSplit distribution:")
print(df["split"].value_counts())

print("\nClass distribution per split:")
print(df.groupby(["label", "split"]).size().unstack(fill_value=0))

print("\nMANIFEST V3 CREATED")
