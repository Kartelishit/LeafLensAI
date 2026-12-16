import pandas as pd
from pathlib import Path

original = pd.read_csv("prepared_data/splits/model_manifest.csv")
clean = pd.read_csv("prepared_data/splits/model_manifest_v2.csv")

print("=" * 70)
print("LEAFLENSAI MANIFEST V2 INTEGRITY AUDIT")
print("=" * 70)

# 1. Record count
print("\n1. RECORD COUNTS")
print("Original:", len(original))
print("Clean:", len(clean))
print("Match:", len(original) == len(clean))

# 2. Split counts
print("\n2. SPLIT COUNTS")
print("Original:")
print(original["split"].value_counts().sort_index())

print("\nClean:")
print(clean["split"].value_counts().sort_index())

# 3. Classes
print("\n3. CLASS COUNTS")
print("Original classes:", original["label"].nunique())
print("Clean classes:", clean["label"].nunique())

# 4. Duplicate IDs
print("\n4. DUPLICATE CHECKS")

if "sample_id" in clean.columns:
    print("Duplicate sample_id:", clean["sample_id"].duplicated().sum())

if "image_path" in clean.columns:
    print("Duplicate image_path:", clean["image_path"].duplicated().sum())

# 5. Split preservation by image path
print("\n5. SPLIT PRESERVATION")

comparison = original[["image_path", "split"]].merge(
    clean[["image_path", "split"]],
    on="image_path",
    suffixes=("_original", "_clean"),
    how="outer",
    indicator=True
)

print("Missing/extra image records:", (comparison["_merge"] != "both").sum())

if "_merge" in comparison.columns:
    matched = comparison[comparison["_merge"] == "both"]
    print(
        "Split changes:",
        (matched["split_original"] != matched["split_clean"]).sum()
    )

# 6. File existence
print("\n6. FILE EXISTENCE")

base = Path.cwd()
missing = []

for p in clean["model_image_path"]:
    if not (base / p).exists():
        missing.append(p)

print("Missing files:", len(missing))

if missing:
    print("First 10 missing paths:")
    for p in missing[:10]:
        print(p)

# 7. Split/class matrix
print("\n7. CLASS DISTRIBUTION BY SPLIT")

matrix = clean.groupby(["label", "split"]).size().unstack(fill_value=0)

for split in ["train", "validation", "test"]:
    if split not in matrix.columns:
        matrix[split] = 0

missing_validation = matrix[matrix["validation"] == 0]
missing_test = matrix[matrix["test"] == 0]

print("Classes missing validation:", len(missing_validation))
print(missing_validation.index.tolist())

print("\nClasses missing test:", len(missing_test))
print(missing_test.index.tolist())

# 8. Merged classes
print("\n8. MERGED CLASS DISTRIBUTIONS")

merged_labels = [
    "pepper_bell_bacterial_spot",
    "pepper_bell_healthy",
    "tomato_spider_mites_two_spotted_spider_mite",
    "plum_pocket_disease",
    "celery_celery_early_blight",
    "celery_celery_anthracnose",
    "eggplant_eggplant_cercospora_spot",
]

for label in merged_labels:
    if label in matrix.index:
        print("\n", label)
        print(matrix.loc[label].to_string())

print("\n" + "=" * 70)
print("AUDIT COMPLETE")
print("=" * 70)
