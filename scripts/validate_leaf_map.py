
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median
import csv
import json

ROOT = Path.home() / "LeafLensAI"

IMAGE_ROOT = ROOT / "PlantVillage-Dataset/raw/color"
MAP_FILE = ROOT / "PlantVillage-Dataset/leaf-map.json"
OUTPUT = ROOT / "reports/leaf_group_audit"

EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"
}


def normalize(value):
    return " ".join(str(value).casefold().split())


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    if not IMAGE_ROOT.is_dir() or not MAP_FILE.is_file():
        raise FileNotFoundError("PlantVillage image or map file missing.")

    data = json.loads(MAP_FILE.read_text(encoding="utf-8"))

    # Index real images by the suffix after ___.
    files_by_key = defaultdict(list)

    image_files = [
        p for p in IMAGE_ROOT.rglob("*")
        if p.is_file() and p.suffix.lower() in EXTENSIONS
    ]

    print(f"Indexing {len(image_files):,} PlantVillage images...")

    for path in image_files:
        stem = path.stem
        key = stem.rsplit("___", 1)[-1]
        files_by_key[normalize(key)].append(path)

    manifest = []
    unmatched = []
    group_images = defaultdict(set)
    group_keys = defaultdict(set)

    matched_keys = 0
    matched_entries = 0
    label_mismatches = 0
    multiple_file_keys = 0
    multiple_entry_keys = 0

    for original_key, values in data.items():
        key = normalize(original_key)
        matching_files = files_by_key.get(key, [])

        if not matching_files:
            unmatched.append({
                "map_key": original_key,
                "entries": json.dumps(values)
            })
            continue

        matched_keys += 1

        if len(matching_files) > 1:
            multiple_file_keys += 1

        if len(values) > 1:
            multiple_entry_keys += 1

        for value in values:
            if not isinstance(value, str) or ":::" not in value:
                raise ValueError(
                    f"Unexpected leaf-map entry: {value!r}"
                )

            label, leaf_id = value.rsplit(":::", 1)
            group_id = (label, leaf_id)

            group_keys[group_id].add(original_key)

            for image_path in matching_files:
                folder_label = image_path.parent.name
                label_match = (
                    normalize(folder_label) == normalize(label)
                )

                if not label_match:
                    label_mismatches += 1

                relative_path = image_path.relative_to(ROOT)

                manifest.append({
                    "relative_path": str(relative_path),
                    "folder_label": folder_label,
                    "mapped_label": label,
                    "leaf_id": leaf_id,
                    "map_key": original_key,
                    "label_match": label_match,
                    "files_for_map_key": len(matching_files)
                })

                matched_entries += 1
                group_images[group_id].add(str(relative_path))

    # Summarize class/leaf groups.
    group_rows = []

    for (label, leaf_id), keys in group_keys.items():
        image_count = len(group_images[(label, leaf_id)])

        group_rows.append({
            "mapped_label": label,
            "leaf_id": leaf_id,
            "map_key_count": len(keys),
            "matched_image_count": image_count
        })

    group_sizes = [
        row["matched_image_count"] for row in group_rows
    ]

    class_labels = {
        value.rsplit(":::", 1)[0]
        for values in data.values()
        for value in values
        if isinstance(value, str) and ":::" in value
    }

    folder_labels = {p.name for p in IMAGE_ROOT.iterdir() if p.is_dir()}

    summary = {
        "plantvillage_image_files": len(image_files),
        "leaf_map_keys": len(data),
        "matched_map_keys": matched_keys,
        "unmatched_map_keys": len(unmatched),
        "matched_entries": matched_entries,
        "label_mismatches": label_mismatches,
        "keys_matching_multiple_files": multiple_file_keys,
        "keys_with_multiple_leaf_entries": multiple_entry_keys,
        "mapped_class_labels": len(class_labels),
        "image_folders_without_leaf_map_labels": sorted(
            folder_labels - class_labels
        ),
        "unique_class_leaf_groups": len(group_rows),
        "median_images_per_leaf_group": (
            median(group_sizes) if group_sizes else 0
        ),
        "maximum_images_per_leaf_group": (
            max(group_sizes) if group_sizes else 0
        ),
        "note": "Diagnostic only. No images or labels modified."
    }

    def write_csv(filename, rows):
        if not rows:
            return

        with (OUTPUT / filename).open(
            "w", newline="", encoding="utf-8-sig"
        ) as file:
            writer = csv.DictWriter(
                file, fieldnames=list(rows[0].keys())
            )
            writer.writeheader()
            writer.writerows(rows)

    write_csv("leaf_group_manifest.csv", manifest)
    write_csv("unmatched_leaf_map_keys.csv", unmatched)
    write_csv("leaf_group_summary.csv", group_rows)

    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\nLEAFLENSAI LEAF GROUP VALIDATION")
    print("=" * 55)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print(f"\nReports saved in: {OUTPUT}")


if __name__ == "__main__":
    main()

