
from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations
import csv
import json

ROOT = Path.home() / "LeafLensAI"

SOURCE = ROOT / "reports/image_quality/exact_duplicates.csv"
OUTPUT = ROOT / "reports/label_review"

def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    if not SOURCE.is_file():
        raise FileNotFoundError(f"Missing report: {SOURCE}")

    groups = defaultdict(list)

    with SOURCE.open(
        "r", newline="", encoding="utf-8"
    ) as file:
        reader = csv.DictReader(file)

        required = {
            "sha256", "dataset", "class_name", "relative_path"
        }

        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Duplicate report is missing required columns")

        for row in reader:
            groups[row["sha256"]].append(row)

    pair_counts = Counter()
    triple_records = []
    multi_label_records = []

    for sha256, records in groups.items():

        locations = sorted({
            (row["dataset"], row["class_name"])
            for row in records
        })

        # Count all distinct dataset/class mappings.
        for first, second in combinations(locations, 2):
            pair_counts[(first, second)] += 1

        # Preserve groups containing three or more file copies.
        if len(records) >= 3:
            triple_records.append({
                "sha256": sha256,
                "copy_count": len(records),
                "locations": json.dumps([
                    {
                        "dataset": row["dataset"],
                        "class_name": row["class_name"],
                        "path": row["relative_path"]
                    }
                    for row in records
                ])
            })

        if len({label for _, label in locations}) > 1:
            multi_label_records.append({
                "sha256": sha256,
                "copy_count": len(records),
                "locations": json.dumps([
                    {
                        "dataset": row["dataset"],
                        "class_name": row["class_name"],
                        "path": row["relative_path"]
                    }
                    for row in records
                ])
            })

    pair_file = OUTPUT / "duplicate_label_pairs.csv"

    with pair_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        fields = [
            "dataset_a", "class_a",
            "dataset_b", "class_b",
            "duplicate_group_count"
        ]

        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for (first, second), count in pair_counts.most_common():
            writer.writerow({
                "dataset_a": first[0],
                "class_a": first[1],
                "dataset_b": second[0],
                "class_b": second[1],
                "duplicate_group_count": count
            })

    triple_file = OUTPUT / "triple_duplicate_groups.csv"

    with triple_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["sha256", "copy_count", "locations"]
        )
        writer.writeheader()
        writer.writerows(triple_records)

    conflict_file = OUTPUT / "multi_label_groups.csv"

    with conflict_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["sha256", "copy_count", "locations"]
        )
        writer.writeheader()
        writer.writerows(multi_label_records)

    summary = {
        "duplicate_groups_reviewed": len(groups),
        "unique_dataset_class_pairings": len(pair_counts),
        "groups_with_three_or_more_copies": len(triple_records),
        "groups_with_different_raw_class_names": len(multi_label_records),
        "outputs": [
            str(pair_file),
            str(triple_file),
            str(conflict_file)
        ]
    }

    summary_file = OUTPUT / "summary.json"
    summary_file.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\nLEAFLENSAI LABEL REVIEW")
    print("=" * 50)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nTop 25 duplicate label mappings:")

    for (first, second), count in pair_counts.most_common(25):
        print(
            f"{count:6,} | "
            f"{first[1]}  <->  {second[1]}"
        )

    print(f"\nReports saved in: {OUTPUT}")


if __name__ == "__main__":
    main()

