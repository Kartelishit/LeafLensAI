
from pathlib import Path
import csv

ROOT = Path.home() / "LeafLensAI"
REPORTS = ROOT / "reports"

PAIR_FILE = REPORTS / "label_review/duplicate_label_pairs.csv"
INVENTORY_FILE = REPORTS / "dataset_audit/class_inventory.csv"
OUTPUT_FILE = REPORTS / "label_review/class_mapping_review.csv"


def load_inventory():
    inventory = {}

    with INVENTORY_FILE.open(
        "r", encoding="utf-8", newline=""
    ) as file:
        for row in csv.DictReader(file):
            key = (row["dataset"], row["class_name"])
            inventory[key] = int(row["image_count"])

    return inventory


def main():
    if not PAIR_FILE.exists() or not INVENTORY_FILE.exists():
        raise FileNotFoundError("Required audit reports are missing.")

    inventory = load_inventory()
    review_rows = []

    with PAIR_FILE.open(
        "r", encoding="utf-8", newline=""
    ) as file:
        for row in csv.DictReader(file):

            a = (row["dataset_a"], row["class_a"])
            b = (row["dataset_b"], row["class_b"])

            if a[0] == "Agri-Foundation" and b[0] == "PlantVillage":
                agri, pv = a, b
            elif b[0] == "Agri-Foundation" and a[0] == "PlantVillage":
                agri, pv = b, a
            else:
                continue

            review_rows.append({
                "agri_class": agri[1],
                "plantvillage_class": pv[1],
                "duplicate_groups": int(
                    row["duplicate_group_count"]
                ),
                "agri_total_images": inventory.get(agri, 0),
                "plantvillage_total_images": inventory.get(pv, 0),
                "approved_equivalent": "",
                "canonical_label": "",
                "reviewer_notes": ""
            })

    review_rows.sort(
        key=lambda row: row["duplicate_groups"],
        reverse=True
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "agri_class",
        "plantvillage_class",
        "duplicate_groups",
        "agri_total_images",
        "plantvillage_total_images",
        "approved_equivalent",
        "canonical_label",
        "reviewer_notes"
    ]

    with OUTPUT_FILE.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(review_rows)

    print("\nLEAFLENSAI CLASS MAPPING REVIEW")
    print("=" * 50)
    print(f"Class pairings requiring review: {len(review_rows)}")
    print("\nTop 10 pairings:")

    for row in review_rows[:10]:
        print(
            f"{row['duplicate_groups']:>6,} | "
            f"{row['agri_class']} <-> "
            f"{row['plantvillage_class']}"
        )

    print(f"\nReview spreadsheet created:\n{OUTPUT_FILE}")
    print("\nNo original dataset files were modified.")


if __name__ == "__main__":
    main()

