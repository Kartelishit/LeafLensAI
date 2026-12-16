
from pathlib import Path
from collections import Counter
import hashlib
import json
import random

import pandas as pd

ROOT = Path.home() / "LeafLensAI"
DATA_ROOT = ROOT / "agri_foundation/agri_foundation_v1"

METADATA = DATA_ROOT / "metadata.csv"
IMAGE_AUDIT = ROOT / "reports/image_quality/image_inventory.csv"

OUTPUT = ROOT / "prepared_data/splits"

SEED = 42
TRAIN_RATIO = 0.80
VALIDATION_RATIO = 0.10
TEST_RATIO = 0.10


def check_inputs():
    for path in (METADATA, IMAGE_AUDIT):
        if not path.is_file():
            raise FileNotFoundError(f"Missing required file: {path}")

    if abs(TRAIN_RATIO + VALIDATION_RATIO + TEST_RATIO - 1.0) > 1e-9:
        raise ValueError("Split ratios must sum to 1.")


def verify_images(df):
    print("Validating image paths...")

    paths = df["release_path"].astype(str)

    if paths.duplicated().any():
        raise ValueError("Duplicate release paths in metadata.")

    if paths.isna().any():
        raise ValueError("Missing release paths.")

    missing = [
        str(path)
        for path in paths
        if not (DATA_ROOT / path).is_file()
    ]

    if missing:
        raise FileNotFoundError(
            f"{len(missing)} image paths are missing. "
            f"Examples: {missing[:5]}"
        )

    parent_labels = paths.map(
        lambda p: Path(p).parent.name
    )

    mismatch = parent_labels != df["label"]

    if mismatch.any():
        raise ValueError(
            "Metadata label does not match image folder. "
            f"Examples:\n{df.loc[mismatch, ['label', 'release_path']].head()}"
        )

    return True


def verify_exact_duplicates():
    print("Checking exact duplicates within Agri-Foundation...")

    audit = pd.read_csv(
        IMAGE_AUDIT,
        usecols=["dataset", "sha256"]
    )

    agri = audit[
        audit["dataset"] == "Agri-Foundation"
    ]

    repeated = agri[
        agri["sha256"].duplicated(keep=False)
    ]

    if not repeated.empty:
        raise ValueError(
            "Exact duplicates exist within Agri-Foundation. "
            "Resolve them before splitting."
        )


def assign_splits(df):
    rng = random.Random(SEED)

    train_rows = []
    validation_rows = []
    test_rows = []
    rare_rows = []

    grouped = df.groupby("label", sort=True)

    for label, group in grouped:
        indices = group.index.tolist()
        rng.shuffle(indices)

        n = len(indices)

        if n >= 10:
            n_test = max(1, round(n * TEST_RATIO))
            n_validation = max(1, round(n * VALIDATION_RATIO))
            n_train = n - n_test - n_validation

        elif n >= 3:
            n_test = 1
            n_validation = 1
            n_train = n - 2

        else:
            n_test = 0
            n_validation = 0
            n_train = n

            rare_rows.append({
                "label": label,
                "image_count": n,
                "reason": "Insufficient images for reliable held-out evaluation"
            })

        train_rows.extend(indices[:n_train])

        validation_rows.extend(
            indices[n_train:n_train + n_validation]
        )

        test_rows.extend(
            indices[n_train + n_validation:]
        )

    result = df.copy()
    result["split"] = ""

    result.loc[train_rows, "split"] = "train"
    result.loc[validation_rows, "split"] = "validation"
    result.loc[test_rows, "split"] = "test"

    if (result["split"] == "").any():
        raise RuntimeError("Some images were not assigned to a split.")

    return result, rare_rows


def main():
    check_inputs()

    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("Loading Agri-Foundation metadata...")

    df = pd.read_csv(METADATA, low_memory=False)

    required = {
        "filename", "label", "crop", "disease",
        "source", "release_path"
    }

    missing_columns = required - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing metadata columns: {sorted(missing_columns)}"
        )

    if df["label"].isna().any():
        raise ValueError("Metadata contains missing labels.")

    df["label"] = df["label"].astype(str).str.strip()
    df["source"] = df["source"].astype(str).str.strip()
    df["release_path"] = df["release_path"].astype(str).str.strip()

    if not df["release_path"].is_unique:
        raise ValueError("Metadata paths are not unique.")

    verify_images(df)
    verify_exact_duplicates()

    print(f"Verified images: {len(df):,}")
    print(f"Classes: {df['label'].nunique():,}")

    manifest = df[
        ["filename", "label", "crop", "disease",
         "source", "release_path"]
    ].copy()

    manifest["image_path"] = manifest["release_path"].map(
        lambda p: (
            DATA_ROOT / p
        ).relative_to(ROOT).as_posix()
    )

    manifest["sample_id"] = manifest["image_path"].map(
        lambda p: hashlib.sha256(
            p.encode("utf-8")
        ).hexdigest()
    )

    manifest, rare_rows = assign_splits(manifest)

    # Final integrity checks.
    if manifest["sample_id"].duplicated().any():
        raise RuntimeError("Duplicate sample IDs detected.")

    if manifest["image_path"].duplicated().any():
        raise RuntimeError("An image occurs more than once.")

    split_sets = {
        split: set(
            manifest.loc[
                manifest["split"] == split,
                "sample_id"
            ]
        )
        for split in ("train", "validation", "test")
    }

    if (
        split_sets["train"] & split_sets["validation"]
        or split_sets["train"] & split_sets["test"]
        or split_sets["validation"] & split_sets["test"]
    ):
        raise RuntimeError("Sample leakage between splits.")

    # Save complete manifest and individual splits.
    manifest.to_csv(
        OUTPUT / "complete_manifest.csv",
        index=False
    )

    for split in ("train", "validation", "test"):
        manifest[
            manifest["split"] == split
        ].to_csv(
            OUTPUT / f"{split}.csv",
            index=False
        )

    pd.DataFrame(rare_rows).to_csv(
        OUTPUT / "rare_classes.csv",
        index=False
    )

    summary = {
        "dataset": "Agri-Foundation",
        "random_seed": SEED,
        "total_images": len(manifest),
        "total_classes": int(manifest["label"].nunique()),
        "split_counts": {
            name: int((manifest["split"] == name).sum())
            for name in ("train", "validation", "test")
        },
        "rare_train_only_classes": len(rare_rows),
        "source_distribution": {
            split: dict(
                Counter(
                    manifest.loc[
                        manifest["split"] == split, "source"
                    ]
                )
            )
            for split in ("train", "validation", "test")
        },
        "physical_leaf_grouping": (
            "Not guaranteed by this initial split. "
            "Agri-Foundation metadata does not expose a verified "
            "physical leaf ID for every image."
        ),
        "near_duplicate_check": "Not yet completed",
        "original_data_modified": False
    }

    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\n" + "=" * 55)
    print("LEAFLENSAI TRAINING MANIFEST")
    print("=" * 55)

    print(f"Total images: {len(manifest):,}")
    print(f"Classes: {manifest['label'].nunique()}")

    for name, count in summary["split_counts"].items():
        print(f"{name.title()}: {count:,}")

    print(f"Rare train-only classes: {len(rare_rows)}")
    print("\nAll image paths verified.")
    print("No exact duplicates within Agri-Foundation.")
    print("No sample IDs shared between splits.")
    print("\nSaved to:", OUTPUT)


if __name__ == "__main__":
    main()

