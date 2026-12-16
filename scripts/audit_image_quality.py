import pandas as pd
from pathlib import Path
from PIL import Image
import hashlib
import time

MANIFEST = Path("prepared_data/splits/model_manifest_v3.csv")
REPORT_DIR = Path("reports/image_quality_v3")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(MANIFEST)
ROOT = Path.cwd()

print("=" * 70)
print("LEAFLENSAI IMAGE QUALITY AUDIT V3")
print("=" * 70)
print("Images to inspect:", len(df))

records = []
start = time.time()

for i, row in enumerate(df.itertuples(index=False), 1):
    path = ROOT / row.model_image_path

    record = {
        "image_path": row.model_image_path,
        "label": row.label,
        "split": row.split,
        "source": row.source,
        "exists": path.exists(),
        "readable": False,
        "width": None,
        "height": None,
        "format": None,
        "file_size": None,
        "sha256": None,
        "error": None,
    }

    try:
        if not path.exists():
            record["error"] = "FILE_NOT_FOUND"
        else:
            record["file_size"] = path.stat().st_size

            # Verify file integrity
            with Image.open(path) as im:
                im.verify()

            # Reopen after verify for metadata
            with Image.open(path) as im:
                record["width"], record["height"] = im.size
                record["format"] = im.format
                record["readable"] = True

            # SHA-256 exact duplicate detection
            digest = hashlib.sha256()

            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(chunk)

            record["sha256"] = digest.hexdigest()

    except Exception as e:
        record["error"] = str(e)

    records.append(record)

    if i % 5000 == 0 or i == len(df):
        elapsed = time.time() - start
        print(f"Processed {i:,}/{len(df):,} | {elapsed:.1f}s")

audit = pd.DataFrame(records)

# Save full report
audit.to_csv(REPORT_DIR / "full_image_audit.csv", index=False)

# Unreadable files
bad = audit[~audit["readable"]]
bad.to_csv(REPORT_DIR / "unreadable_images.csv", index=False)

# Duplicate hash groups
valid = audit[audit["sha256"].notna()].copy()

duplicate_mask = valid["sha256"].duplicated(keep=False)
duplicates = valid[duplicate_mask].sort_values("sha256")

duplicates.to_csv(REPORT_DIR / "exact_duplicates.csv", index=False)

# Cross-split duplicates
cross_split_groups = []

for digest, group in duplicates.groupby("sha256"):
    splits = group["split"].unique()

    if len(splits) > 1:
        cross_split_groups.append(group)

if cross_split_groups:
    cross_split = pd.concat(cross_split_groups)
else:
    cross_split = pd.DataFrame(columns=duplicates.columns)

cross_split.to_csv(
    REPORT_DIR / "cross_split_duplicates.csv",
    index=False
)

# Dimension report
audit["dimensions"] = (
    audit["width"].astype("Int64").astype(str)
    + "x"
    + audit["height"].astype("Int64").astype(str)
)

dimension_counts = audit["dimensions"].value_counts(dropna=False)
dimension_counts.to_csv(REPORT_DIR / "dimension_counts.csv")

# Summary
print("\n" + "=" * 70)
print("AUDIT SUMMARY")
print("=" * 70)

print("Total records:", len(audit))
print("Unreadable/missing images:", len(bad))
print("Images with calculated hashes:", valid["sha256"].notna().sum())
print("Images participating in duplicate groups:", len(duplicates))
print("Cross-split duplicate records:", len(cross_split))

print("\nMost common image dimensions:")
print(dimension_counts.head(15))

print("\nReport files:")
for file in sorted(REPORT_DIR.iterdir()):
    print(file)

print("\nElapsed seconds:", round(time.time() - start, 2))
print("\nIMAGE QUALITY AUDIT COMPLETE")
