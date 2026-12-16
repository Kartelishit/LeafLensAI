
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import csv
import json

from tqdm import tqdm

# --------------------------------------------------
# LeafLensAI: Dataset Audit
# Read-only: never moves, renames or deletes images.
# --------------------------------------------------

ROOT = Path.home() / "LeafLensAI"

DATASETS = {
    "Agri-Foundation": (
        ROOT / "agri_foundation/agri_foundation_v1/data"
    ),
    "PlantVillage": (
        ROOT / "PlantVillage-Dataset/raw/color"
    ),
}

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"
}

SMALL_CLASS_THRESHOLD = 50
OUTPUT_DIR = ROOT / "reports" / "dataset_audit"


def audit_dataset(name: str, dataset_path: Path):
    if not dataset_path.is_dir():
        raise FileNotFoundError(
            f"Dataset folder not found: {dataset_path}"
        )

    class_dirs = sorted(
        path for path in dataset_path.iterdir()
        if path.is_dir()
    )

    class_records = []
    total_images = 0
    total_other_files = 0
    total_classes = len(class_dirs)

    for class_dir in tqdm(
        class_dirs,
        desc=f"Scanning {name}",
        unit="class"
    ):
        image_count = 0
        other_file_count = 0
        extensions = Counter()

        for file_path in class_dir.rglob("*"):
            if not file_path.is_file():
                continue

            if file_path.suffix.lower() in IMAGE_EXTENSIONS:
                image_count += 1
                extensions[file_path.suffix.lower()] += 1
            else:
                other_file_count += 1

        total_images += image_count
        total_other_files += other_file_count

        class_records.append({
            "dataset": name,
            "class_name": class_dir.name,
            "image_count": image_count,
            "other_file_count": other_file_count,
            "extensions": json.dumps(dict(extensions))
        })

    summary = {
        "dataset": name,
        "path": str(dataset_path),
        "class_count": total_classes,
        "image_count": total_images,
        "other_file_count": total_other_files,
        "classes_with_images": sum(
            r["image_count"] > 0 for r in class_records
        ),
        "classes_under_50_images": sum(
            0 < r["image_count"] < SMALL_CLASS_THRESHOLD
            for r in class_records
        ),
        "empty_classes": sum(
            r["image_count"] == 0 for r in class_records
        )
    }

    return class_records, summary


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_records = []
    summaries = []

    for name, path in DATASETS.items():
        records, summary = audit_dataset(name, path)
        all_records.extend(records)
        summaries.append(summary)

    # Save class-level inventory.
    csv_path = OUTPUT_DIR / "class_inventory.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "dataset",
                "class_name",
                "image_count",
                "other_file_count",
                "extensions"
            ]
        )
        writer.writeheader()
        writer.writerows(all_records)

    # Save summary.
    total_images = sum(
        item["image_count"] for item in summaries
    )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_images": total_images,
        "datasets": summaries
    }

    json_path = OUTPUT_DIR / "summary.json"

    json_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print("\n" + "=" * 55)
    print("         LEAFLENSAI DATASET AUDIT")
    print("=" * 55)

    for item in summaries:
        print(f"\nDataset: {item['dataset']}")
        print(f"Classes: {item['class_count']}")
        print(f"Valid image files: {item['image_count']:,}")
        print(
            f"Classes with fewer than 50 images: "
            f"{item['classes_under_50_images']}"
        )
        print(f"Empty classes: {item['empty_classes']}")

    print("\nCombined raw image count:", f"{total_images:,}")
    print("\nReports saved:")
    print(csv_path)
    print(json_path)


if __name__ == "__main__":
    main()

