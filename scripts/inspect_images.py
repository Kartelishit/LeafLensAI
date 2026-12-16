
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from PIL import Image
from tqdm import tqdm
import csv
import json
import os
import time

ROOT = Path.home() / "LeafLensAI"

DATASETS = {
    "Agri-Foundation": ROOT / "agri_foundation/agri_foundation_v1/data",
    "PlantVillage": ROOT / "PlantVillage-Dataset/raw/color",
}

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
OUTPUT = ROOT / "reports" / "image_quality"

WORKERS = 4
BATCH_SIZE = 200
HASH_CHUNK_SIZE = 1024 * 1024


def collect_images():
    items = []

    for dataset, root in DATASETS.items():
        if not root.is_dir():
            raise FileNotFoundError(f"Missing dataset: {root}")

        for class_dir in sorted(root.iterdir()):
            if not class_dir.is_dir():
                continue

            for path in class_dir.rglob("*"):
                if path.is_file() and path.suffix.lower() in EXTENSIONS:
                    items.append((dataset, class_dir.name, path))

    return items


def calculate_sha256(path):
    digest = sha256()

    with path.open("rb") as file:
        while chunk := file.read(HASH_CHUNK_SIZE):
            digest.update(chunk)

    return digest.hexdigest()


def inspect_image(item):
    dataset, class_name, path = item

    record = {
        "dataset": dataset,
        "class_name": class_name,
        "relative_path": str(path.relative_to(ROOT)),
        "file_size_bytes": path.stat().st_size,
        "sha256": "",
        "width": "",
        "height": "",
        "format": "",
        "valid": False,
        "error": "",
    }

    try:
        record["sha256"] = calculate_sha256(path)

        with Image.open(path) as image:
            record["format"] = image.format or ""
            record["width"], record["height"] = image.size
            image.load()

        record["valid"] = True

    except Exception as error:
        record["error"] = (
            f"{type(error).__name__}: {str(error)[:200]}"
        )

    return record


def write_csv(path, records, fields):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def main():
    start = time.time()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("Collecting image paths...")
    items = collect_images()
    print(f"Found {len(items):,} image files.")

    batches = [
        items[i:i + BATCH_SIZE]
        for i in range(0, len(items), BATCH_SIZE)
    ]

    records = []
    hash_groups = defaultdict(list)

    print("\nChecking image integrity and SHA-256 hashes...")

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = [
            executor.submit(
                lambda batch: [inspect_image(item) for item in batch],
                batch
            )
            for batch in batches
        ]

        with tqdm(total=len(items), unit="images") as progress:
            for future in as_completed(futures):
                batch_results = future.result()
                records.extend(batch_results)

                for record in batch_results:
                    digest = record["sha256"]
                    if digest:
                        hash_groups[digest].append(record)

                progress.update(len(batch_results))

    valid = [r for r in records if r["valid"]]
    corrupted = [r for r in records if not r["valid"]]

    duplicate_rows = []
    duplicate_groups = 0
    cross_dataset_groups = 0
    label_conflict_groups = 0

    for digest, group in hash_groups.items():
        if len(group) < 2:
            continue

        duplicate_groups += 1

        datasets = sorted({r["dataset"] for r in group})
        labels = sorted({r["class_name"] for r in group})

        cross_dataset = len(datasets) > 1
        label_conflict = len(labels) > 1

        cross_dataset_groups += int(cross_dataset)
        label_conflict_groups += int(label_conflict)

        for record in group:
            duplicate_rows.append({
                "duplicate_group": digest[:16],
                "sha256": digest,
                "group_size": len(group),
                "cross_dataset": cross_dataset,
                "different_raw_class_labels": label_conflict,
                "class_names": " | ".join(labels),
                "dataset_names": " | ".join(datasets),
                "dataset": record["dataset"],
                "class_name": record["class_name"],
                "relative_path": record["relative_path"],
            })

    inventory_fields = [
        "dataset", "class_name", "relative_path",
        "file_size_bytes", "sha256", "width", "height",
        "format", "valid", "error"
    ]

    duplicate_fields = [
        "duplicate_group", "sha256", "group_size",
        "cross_dataset", "different_raw_class_labels",
        "class_names", "dataset_names",
        "dataset", "class_name", "relative_path"
    ]

    write_csv(
        OUTPUT / "image_inventory.csv",
        records,
        inventory_fields
    )

    write_csv(
        OUTPUT / "corrupted_images.csv",
        corrupted,
        inventory_fields
    )

    write_csv(
        OUTPUT / "exact_duplicates.csv",
        duplicate_rows,
        duplicate_fields
    )

    summary = {
        "total_files": len(records),
        "valid_images": len(valid),
        "failed_images": len(corrupted),
        "exact_duplicate_groups": duplicate_groups,
        "files_in_duplicate_groups": len(duplicate_rows),
        "cross_dataset_duplicate_groups": cross_dataset_groups,
        "potential_label_conflict_groups": label_conflict_groups,
        "workers": WORKERS,
        "elapsed_seconds": round(time.time() - start, 2),
        "note": (
            "No original files were modified or deleted. "
            "Duplicate and label-conflict findings require review."
        ),
    }

    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\n" + "=" * 55)
    print("LEAFLENSAI IMAGE QUALITY REPORT")
    print("=" * 55)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print(f"\nReports saved in: {OUTPUT}")


if __name__ == "__main__":
    main()

