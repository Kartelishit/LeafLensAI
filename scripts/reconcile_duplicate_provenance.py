
from pathlib import Path
from collections import Counter, defaultdict
import pandas as pd
import json

ROOT = Path.home() / "LeafLensAI"

DUPLICATES = ROOT / "reports/image_quality/exact_duplicates.csv"
METADATA = ROOT / "agri_foundation/agri_foundation_v1/metadata.csv"
OUTPUT = ROOT / "reports/provenance_audit"

AGRI_PREFIX = "agri_foundation/agri_foundation_v1"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("Loading duplicate report...")
    duplicates = pd.read_csv(DUPLICATES, dtype=str)

    print("Loading Agri-Foundation metadata...")
    metadata = pd.read_csv(METADATA, low_memory=False)

    required = {
        "label", "crop", "disease", "source", "release_path"
    }
    missing = required - set(metadata.columns)

    if missing:
        raise ValueError(f"Missing metadata fields: {sorted(missing)}")

    # Convert metadata release paths into actual inventory paths.
    metadata["inventory_path"] = metadata["release_path"].map(
        lambda p: (
            (Path(AGRI_PREFIX) / Path(str(p))).as_posix()
            if pd.notna(p) else ""
        )
    )

    if metadata["inventory_path"].duplicated().any():
        raise ValueError("Duplicate metadata inventory paths detected.")

    meta_lookup = metadata.set_index("inventory_path").to_dict("index")

    cross_group_count = 0
    agri_matched_paths = set()
    pv_matched_paths = set()

    provenance_rows = []
    crosswalk_counts = Counter()
    source_image_counts = Counter()
    source_group_counts = Counter()

    print("Reconciling exact duplicate groups...")

    for sha, group in duplicates.groupby("sha256", sort=False):
        agri = group[group["dataset"] == "Agri-Foundation"]
        pv = group[group["dataset"] == "PlantVillage"]

        if agri.empty or pv.empty:
            continue

        cross_group_count += 1

        pv_paths = sorted(set(pv["relative_path"]))
        pv_labels = sorted(set(pv["class_name"]))

        pv_matched_paths.update(pv_paths)

        for _, row in agri.iterrows():
            agri_path = row["relative_path"]
            agri_label = row["class_name"]
            meta = meta_lookup.get(agri_path)

            if meta is None:
                raise ValueError(
                    f"Agri image missing from metadata: {agri_path}"
                )

            if str(meta["label"]) != agri_label:
                raise ValueError(
                    f"Label mismatch for {agri_path}: "
                    f"{meta['label']} != {agri_label}"
                )

            source = str(meta["source"])
            agri_matched_paths.add(agri_path)

            source_image_counts[source] += 1
            source_group_counts[source] += 1

            for pv_label in pv_labels:
                crosswalk_counts[
                    (pv_label, agri_label, str(meta["crop"]),
                     str(meta["disease"]), source)
                ] += 1

            provenance_rows.append({
                "sha256": sha,
                "agri_path": agri_path,
                "agri_canonical_label": agri_label,
                "crop": meta["crop"],
                "disease": meta["disease"],
                "original_source": source,
                "plantvillage_labels": json.dumps(pv_labels),
                "plantvillage_paths": json.dumps(pv_paths),
                "metadata_verified": True,
            })

    # Preserve one row per Agri image involved in cross-dataset overlap.
    provenance = pd.DataFrame(provenance_rows)

    provenance.to_csv(
        OUTPUT / "exact_duplicate_provenance.csv",
        index=False
    )

    # Build crosswalk between PlantVillage folders and Agri labels.
    crosswalk_rows = [
        {
            "plantvillage_class": pv_label,
            "agri_canonical_label": agri_label,
            "crop": crop,
            "disease": disease,
            "agri_source": source,
            "shared_exact_hash_groups": count,
        }
        for (
            pv_label, agri_label, crop, disease, source
        ), count in crosswalk_counts.items()
    ]

    crosswalk = pd.DataFrame(crosswalk_rows)

    crosswalk.to_csv(
        OUTPUT / "plantvillage_agri_crosswalk.csv",
        index=False
    )

    source_report = pd.DataFrame([
        {
            "source": source,
            "matched_agri_images": count,
            "matched_exact_groups": source_group_counts[source],
        }
        for source, count in source_image_counts.most_common()
    ])

    source_report.to_csv(
        OUTPUT / "source_overlap.csv",
        index=False
    )

    pv_inventory = ROOT / "reports/dataset_audit/class_inventory.csv"
    inventory = pd.read_csv(pv_inventory)

    pv_total = int(
        inventory.loc[
            inventory["dataset"] == "PlantVillage",
            "image_count"
        ].sum()
    )

    agri_total = len(metadata)

    summary = {
        "agri_foundation_metadata_images": agri_total,
        "plantvillage_total_images": pv_total,
        "cross_dataset_exact_duplicate_groups": cross_group_count,
        "unique_agri_images_in_overlap": len(agri_matched_paths),
        "unique_plantvillage_images_in_overlap": len(pv_matched_paths),
        "plantvillage_images_without_exact_agri_match": (
            pv_total - len(pv_matched_paths)
        ),
        "agri_metadata_matches": len(provenance),
        "all_agri_metadata_labels_verified": True,
        "interpretation": (
            "Exact hash matches only. Unmatched images may still "
            "be near-duplicates. They must be checked separately."
        ),
    }

    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\n" + "=" * 58)
    print("LEAFLENSAI DUPLICATE PROVENANCE REPORT")
    print("=" * 58)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nOverlap by original source:")
    print(source_report.to_string(index=False))

    print(f"\nReports saved in: {OUTPUT}")
    print("No original images or labels were modified.")


if __name__ == "__main__":
    main()

