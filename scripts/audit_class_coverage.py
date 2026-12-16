
from pathlib import Path
from collections import defaultdict
import csv
import json

ROOT = Path.home() / "LeafLensAI"

INVENTORY = ROOT / "reports/dataset_audit/class_inventory.csv"
MAPPING = ROOT / "reports/label_review/proposed_class_mapping.json"

OUTPUT = ROOT / "reports/label_review"

DATASETS = {"Agri-Foundation", "PlantVillage"}


def main():
    if not INVENTORY.is_file() or not MAPPING.is_file():
        raise FileNotFoundError("Required audit reports are missing.")

    with INVENTORY.open(
        "r", encoding="utf-8", newline=""
    ) as file:
        inventory = list(csv.DictReader(file))

    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))

    if mapping["status"] != "proposed_not_approved_for_training":
        raise ValueError("Unexpected mapping approval status.")

    mapped = {}

    for group in mapping["mapping_groups"]:
        for alias in group["aliases"]:
            key = (alias["dataset"], alias["folder"])

            if key in mapped:
                raise ValueError(f"Folder mapped more than once: {key}")

            mapped[key] = group

    inventory_keys = set()
    rows = []

    for item in inventory:
        dataset = item["dataset"]
        folder = item["class_name"]
        key = (dataset, folder)

        inventory_keys.add(key)

        group = mapped.get(key)

        rows.append({
            "dataset": dataset,
            "original_folder": folder,
            "image_count": int(item["image_count"]),
            "mapping_status": (
                "PROPOSED_MAPPED" if group else "NEEDS_REVIEW"
            ),
            "canonical_id": (
                group["canonical_id"] if group else ""
            ),
            "display_name": (
                group["display_name"] if group else ""
            ),
        })

    missing = set(mapped) - inventory_keys

    if missing:
        raise ValueError(
            f"Mapping refers to missing folders: {sorted(missing)}"
        )

    unknown_datasets = {
        item["dataset"] for item in inventory
    } - DATASETS

    if unknown_datasets:
        raise ValueError(f"Unknown datasets: {unknown_datasets}")

    OUTPUT.mkdir(parents=True, exist_ok=True)

    rows.sort(
        key=lambda x: (x["dataset"], x["original_folder"])
    )

    fields = [
        "dataset",
        "original_folder",
        "image_count",
        "mapping_status",
        "canonical_id",
        "display_name",
    ]

    with (OUTPUT / "class_coverage.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    pending = [
        row for row in rows
        if row["mapping_status"] == "NEEDS_REVIEW"
    ]

    with (OUTPUT / "unmapped_classes.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(pending)

    summary = {}

    for dataset in sorted(DATASETS):
        dataset_rows = [
            row for row in rows if row["dataset"] == dataset
        ]

        summary[dataset] = {
            "total_classes": len(dataset_rows),
            "proposed_mapped_classes": sum(
                r["mapping_status"] == "PROPOSED_MAPPED"
                for r in dataset_rows
            ),
            "classes_needing_review": sum(
                r["mapping_status"] == "NEEDS_REVIEW"
                for r in dataset_rows
            ),
            "total_images": sum(
                r["image_count"] for r in dataset_rows
            ),
            "unmapped_images": sum(
                r["image_count"] for r in dataset_rows
                if r["mapping_status"] == "NEEDS_REVIEW"
            ),
        }

    report = {
        "mapping_status": "proposed_not_approved",
        "total_source_folders": len(rows),
        "proposed_mapping_groups": len(
            mapping["mapping_groups"]
        ),
        "folders_in_proposed_mappings": len(mapped),
        "folders_needing_review": len(pending),
        "datasets": summary,
    }

    (OUTPUT / "coverage_summary.json").write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\nLEAFLENSAI CLASS COVERAGE")
    print("=" * 55)

    for dataset, stats in summary.items():
        print(f"\n{dataset}")
        for name, value in stats.items():
            print(f"  {name}: {value:,}")

    print("\nTotal source folders:", len(rows))
    print("Proposed mapping groups:", len(mapping["mapping_groups"]))
    print("Folders needing review:", len(pending))

    print("\nLargest unmapped classes:")
    for row in sorted(
        pending,
        key=lambda x: x["image_count"],
        reverse=True
    )[:20]:
        print(
            f"{row['image_count']:>7,} | "
            f"{row['dataset']} | {row['original_folder']}"
        )

    print("\nReports saved in:", OUTPUT)
    print("No original images or labels were modified.")


if __name__ == "__main__":
    main()

