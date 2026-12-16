import pandas as pd
from pathlib import Path

SOURCE = Path("prepared_data/splits/model_manifest.csv")
OUTPUT = Path("prepared_data/splits/model_manifest_v2.csv")

df = pd.read_csv(SOURCE)

# Only metadata-supported naming aliases.
# Wheat bacterial streak is intentionally excluded pending further verification.
mapping = {
    "pepper_,_bell_bacterial_spot": "pepper_bell_bacterial_spot",
    "pepper_bell_bell_bacterial_spot": "pepper_bell_bacterial_spot",

    "pepper_,_bell_healthy": "pepper_bell_healthy",

    "tomato_spider_mites_two-spotted_spider_mite":
        "tomato_spider_mites_two_spotted_spider_mite",

    "plum_plum_pocket_disease": "plum_pocket_disease",

    "celery_early_blight": "celery_celery_early_blight",

    "celery_anthracnose": "celery_celery_anthracnose",

    "eggplant_cercospora_spot":
        "eggplant_eggplant_cercospora_spot",
}

df["original_label"] = df["label"]
df["label"] = df["label"].replace(mapping)

# Preserve the original manifest and split assignments.
df.to_csv(OUTPUT, index=False)

print("CLEAN MANIFEST CREATED")
print(f"Output: {OUTPUT}")
print(f"Total records: {len(df)}")
print(f"Original classes: {df['original_label'].nunique()}")
print(f"New classes: {df['label'].nunique()}")

print("\nMerged label counts:")
for old, new in mapping.items():
    old_count = (df["original_label"] == old).sum()
    if old_count:
        print(f"{old} -> {new}: {old_count}")

print("\nSplit distribution:")
print(df.groupby(["label", "split"]).size().unstack(fill_value=0).head())

print("\nSplit totals:")
print(df["split"].value_counts())

print("\nCLEAN MANIFEST V2 COMPLETE")
