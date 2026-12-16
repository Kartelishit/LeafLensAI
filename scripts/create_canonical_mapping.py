
from pathlib import Path
import csv
import json

ROOT = Path.home() / "LeafLensAI"

AGRI = ROOT / "agri_foundation/agri_foundation_v1/data"
PV = ROOT / "PlantVillage-Dataset/raw/color"

PAIR_REPORT = ROOT / "reports/label_review/duplicate_label_pairs.csv"
OUTPUT_DIR = ROOT / "reports/label_review"

# Explicit mappings only. No automatic fuzzy label merging.
MAPPINGS = [
    ("tomato_yellow_curl_virus", "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
     "tomato__yellow_leaf_curl_virus", "Tomato yellow leaf curl virus"),

    ("soybean_healthy", "Soybean___healthy",
     "soybean__healthy", "Soybean healthy"),

    ("orange_haunglongbing_(citrus_greening)",
     "Orange___Haunglongbing_(Citrus_greening)",
     "citrus__huanglongbing", "Citrus greening (Huanglongbing)"),

    ("peach_bacterial_spot", "Peach___Bacterial_spot",
     "peach__bacterial_spot", "Peach bacterial spot"),

    ("tomato_bacterial_spot", "Tomato___Bacterial_spot",
     "tomato__bacterial_spot", "Tomato bacterial spot"),

    ("tomato_late_blight", "Tomato___Late_blight",
     "tomato__late_blight", "Tomato late blight"),

    ("squash_powdery_mildew", "Squash___Powdery_mildew",
     "squash__powdery_mildew", "Squash powdery mildew"),

    ("tomato_septoria_spot", "Tomato___Septoria_leaf_spot",
     "tomato__septoria_leaf_spot", "Tomato Septoria leaf spot"),

    ("tomato_spider_mites_two_spotted_spider_mite",
     "Tomato___Spider_mites Two-spotted_spider_mite",
     "tomato__two_spotted_spider_mites",
     "Tomato two-spotted spider mites"),

    ("apple_healthy", "Apple___healthy",
     "apple__healthy", "Apple healthy"),

    ("tomato_healthy", "Tomato___healthy",
     "tomato__healthy", "Tomato healthy"),

    ("blueberry_healthy", "Blueberry___healthy",
     "blueberry__healthy", "Blueberry healthy"),

    ("pepper_bell_healthy", "Pepper,_bell___healthy",
     "pepper_bell__healthy", "Bell pepper healthy"),

    ("tomato_target_spot", "Tomato___Target_Spot",
     "tomato__target_spot", "Tomato target spot"),

    ("grape_esca_(black_measles)", "Grape___Esca_(Black_Measles)",
     "grape__esca", "Grape Esca (black measles)"),

    ("corn_(maize)_common_rust", "Corn_(maize)___Common_rust_",
     "corn__common_rust", "Corn common rust"),

    ("grape_black_rot", "Grape___Black_rot",
     "grape__black_rot", "Grape black rot"),

    ("corn_(maize)_healthy", "Corn_(maize)___healthy",
     "corn__healthy", "Corn healthy"),

    ("strawberry_scorch", "Strawberry___Leaf_scorch",
     "strawberry__leaf_scorch", "Strawberry leaf scorch"),

    ("grape_blight_(isariopsis_spot)",
     "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
     "grape__isariopsis_leaf_blight",
     "Grape Isariopsis leaf blight"),

    ("cherry_(including_sour)_powdery_mildew",
     "Cherry_(including_sour)___Powdery_mildew",
     "cherry__powdery_mildew", "Cherry powdery mildew"),

    ("potato_early_blight", "Potato___Early_blight",
     "potato__early_blight", "Potato early blight"),

    ("potato_late_blight", "Potato___Late_blight",
     "potato__late_blight", "Potato late blight"),

    ("tomato_early_blight", "Tomato___Early_blight",
     "tomato__early_blight", "Tomato early blight"),

    ("pepper_bell_bacterial_spot", "Pepper,_bell___Bacterial_spot",
     "pepper_bell__bacterial_spot", "Bell pepper bacterial spot"),

    ("corn_(maize)_northern_blight",
     "Corn_(maize)___Northern_Leaf_Blight",
     "corn__northern_leaf_blight", "Corn northern leaf blight"),

    ("tomato_mold", "Tomato___Leaf_Mold",
     "tomato__leaf_mold", "Tomato leaf mold"),

    ("cherry_(including_sour)_healthy",
     "Cherry_(including_sour)___healthy",
     "cherry__healthy", "Cherry healthy"),

    ("apple_scab", "Apple___Apple_scab",
     "apple__scab", "Apple scab"),

    ("apple_black_rot", "Apple___Black_rot",
     "apple__black_rot", "Apple black rot"),

    ("corn_(maize)_cercospora_spot_gray_spot",
     "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
     "corn__gray_leaf_spot", "Corn gray leaf spot"),

    ("strawberry_healthy", "Strawberry___healthy",
     "strawberry__healthy", "Strawberry healthy"),

    ("grape_healthy", "Grape___healthy",
     "grape__healthy", "Grape healthy"),

    ("tomato_mosaic_virus", "Tomato___Tomato_mosaic_virus",
     "tomato__mosaic_virus", "Tomato mosaic virus"),

    ("raspberry_healthy", "Raspberry___healthy",
     "raspberry__healthy", "Raspberry healthy"),

    ("peach_healthy", "Peach___healthy",
     "peach__healthy", "Peach healthy"),

    ("apple_cedar_rust", "Apple___Cedar_apple_rust",
     "apple__cedar_apple_rust", "Apple cedar apple rust"),

    ("potato_healthy", "Potato___healthy",
     "potato__healthy", "Potato healthy"),
]


def main():
    if not PAIR_REPORT.is_file():
        raise FileNotFoundError(PAIR_REPORT)

    with PAIR_REPORT.open(
        "r", encoding="utf-8", newline=""
    ) as file:
        report_rows = list(csv.DictReader(file))

    observed = {
        (row["class_a"], row["class_b"]): int(
            row["duplicate_group_count"]
        )
        for row in report_rows
        if row["dataset_a"] == "Agri-Foundation"
        and row["dataset_b"] == "PlantVillage"
    }

    proposed = {(a, p) for a, p, *_ in MAPPINGS}

    missing_pairs = proposed - observed.keys()
    unexpected_pairs = observed.keys() - proposed

    if missing_pairs or unexpected_pairs:
        raise ValueError(
            f"Mapping validation failed.\n"
            f"Missing expected pairs: {sorted(missing_pairs)}\n"
            f"Unmapped observed pairs: {sorted(unexpected_pairs)}"
        )

    groups = []
    csv_rows = []

    for agri, pv, canonical_id, display_name in MAPPINGS:
        agri_path = AGRI / agri
        pv_path = PV / pv

        if not agri_path.is_dir() or not pv_path.is_dir():
            raise FileNotFoundError(
                f"Class folder missing: {agri_path} or {pv_path}"
            )

        duplicate_count = observed[(agri, pv)]

        group = {
            "canonical_id": canonical_id,
            "display_name": display_name,
            "review_status": "proposed_requires_approval",
            "exact_duplicate_groups": duplicate_count,
            "aliases": [
                {"dataset": "Agri-Foundation", "folder": agri},
                {"dataset": "PlantVillage", "folder": pv},
            ],
        }

        groups.append(group)

        csv_rows.append({
            "canonical_id": canonical_id,
            "display_name": display_name,
            "agri_folder": agri,
            "plantvillage_folder": pv,
            "exact_duplicate_groups": duplicate_count,
            "review_status": "proposed_requires_approval",
        })

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    json_path = OUTPUT_DIR / "proposed_class_mapping.json"
    csv_path = OUTPUT_DIR / "proposed_class_mapping.csv"

    document = {
        "project": "LeafLensAI",
        "mapping_version": 1,
        "status": "proposed_not_approved_for_training",
        "policy": (
            "Only explicit aliases are grouped. "
            "Other classes remain separate until reviewed."
        ),
        "mapping_groups": groups,
    }

    json_path.write_text(
        json.dumps(document, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    with csv_path.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(csv_rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(csv_rows)

    print("\nLEAFLENSAI CANONICAL MAPPING")
    print("=" * 50)
    print(f"Verified folder pairs: {len(groups)}")
    print("Missing folder pairs: 0")
    print("Unmapped observed pairs: 0")
    print("\nStatus: PROPOSED - NOT YET APPROVED")
    print(f"\nJSON: {json_path}")
    print(f"CSV:  {csv_path}")
    print("\nNo original images or labels were modified.")


if __name__ == "__main__":
    main()

