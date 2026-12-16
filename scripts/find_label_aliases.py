
from pathlib import Path
from collections import defaultdict
import csv
import json
import re

ROOT = Path.home() / "LeafLensAI"

SOURCE = ROOT / "reports/dataset_audit/class_inventory.csv"
OUTPUT_DIR = ROOT / "reports/label_review"


def normalize_label(name):
    """Normalize formatting without removing disease-specific words."""
    name = name.lower().replace("___", "_")
    name = re.sub(r"[\s\-]+", "_", name)
    name = re.sub(r"[^a-z0-9]+", "_", name)

    tokens = [token for token in name.split("_") if token]

    # Remove repeated adjacent tokens only.
    cleaned = []
    for token in tokens:
        if not cleaned or cleaned[-1] != token:
            cleaned.append(token)

    return "_".join(cleaned)


def main():
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    groups = defaultdict(list)

    with SOURCE.open(
        "r", encoding="utf-8", newline=""
    ) as file:
        for row in csv.DictReader(file):
            key = normalize_label(row["class_name"])

            groups[key].append({
                "dataset": row["dataset"],
                "original_class": row["class_name"],
                "image_count": int(row["image_count"]),
            })

    candidates = {
        key: entries
        for key, entries in groups.items()
        if len(entries) > 1
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / "naming_alias_candidates.csv"

    fields = [
        "normalized_label",
        "dataset",
        "original_class",
        "image_count",
        "candidate_group_size",
        "review_status",
    ]

    records = []

    for key, entries in sorted(candidates.items()):
        for entry in entries:
            records.append({
                "normalized_label": key,
                "dataset": entry["dataset"],
                "original_class": entry["original_class"],
                "image_count": entry["image_count"],
                "candidate_group_size": len(entries),
                "review_status": "NOT_APPROVED_REQUIRES_REVIEW",
            })

    records.sort(
        key=lambda row: (
            row["normalized_label"],
            row["dataset"],
            row["original_class"]
        )
    )

    with output_file.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    summary = {
        "source_class_folders": sum(
            len(entries) for entries in groups.values()
        ),
        "candidate_groups": len(candidates),
        "candidate_folder_entries": len(records),
        "policy": (
            "Naming similarity is not proof of disease equivalence. "
            "No classes were merged."
        ),
    }

    (OUTPUT_DIR / "naming_alias_summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\nLEAFLENSAI NAMING ALIAS AUDIT")
    print("=" * 55)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nCandidate groups:")

    for key, entries in sorted(candidates.items()):
        print(f"\n{key}")
        for entry in entries:
            print(
                f"  {entry['dataset']} | "
                f"{entry['original_class']} | "
                f"{entry['image_count']:,} images"
            )

    print(f"\nCSV report: {output_file}")
    print("No original data or labels were modified.")


if __name__ == "__main__":
    main()

