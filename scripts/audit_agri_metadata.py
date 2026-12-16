from pathlib import Path
from collections import Counter
import pandas as pd
import json

ROOT = Path.home() / "LeafLensAI"
DATA_ROOT = ROOT / "agri_foundation/agri_foundation_v1"
DATA = DATA_ROOT / "data"
META = DATA_ROOT / "metadata.csv"
OUT = ROOT / "reports/metadata_audit"

def main():
    OUT.mkdir(parents=True, exist_ok=True)

    if not META.is_file():
        raise FileNotFoundError(META)

    df = pd.read_csv(META, low_memory=False)

    required = {
        "filename", "label", "crop", "disease",
        "source", "path", "release_path"
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing metadata columns: {sorted(missing)}")

    df["label"] = df["label"].astype("string").str.strip()
    df["source"] = df["source"].astype("string").str.strip()

    folders = {
        p.name for p in DATA.iterdir() if p.is_dir()
    }

    metadata_labels = set(df["label"].dropna())

    df["release_file_exists"] = df["release_path"].map(
        lambda value: (
            (DATA_ROOT / str(value)).is_file()
            if pd.notna(value) else False
        )
    )

    df["release_folder"] = df["release_path"].map(
        lambda value: (
            Path(str(value)).parent.name
            if pd.notna(value) else ""
        )
    )

    df["label_folder_matches"] = (
        df["label"] == df["release_folder"]
    )

    df["metadata_label_has_folder"] = df["label"].isin(folders)

    source_counts = (
        df.groupby("source", dropna=False)
        .agg(
            image_records=("filename", "size"),
            unique_labels=("label", "nunique"),
            unique_crops=("crop", "nunique"),
            unique_diseases=("disease", "nunique")
        )
        .reset_index()
    )

    class_counts = (
        df.groupby(["label", "crop", "disease"], dropna=False)
        .size()
        .reset_index(name="metadata_records")
        .sort_values("metadata_records", ascending=False)
    )

    duplicate_paths = df[
        df["release_path"].duplicated(keep=False)
    ].copy()

    issues = df[
        (~df["release_file_exists"])
        | (~df["label_folder_matches"])
        | (~df["metadata_label_has_folder"])
    ].copy()

    summary = {
        "metadata_rows": len(df),
        "metadata_unique_labels": int(df["label"].nunique()),
        "metadata_unique_sources": int(df["source"].nunique()),
        "actual_class_folders": len(folders),
        "metadata_release_paths_found": int(
            df["release_file_exists"].sum()
        ),
        "metadata_release_paths_missing": int(
            (~df["release_file_exists"]).sum()
        ),
        "label_folder_mismatches": int(
            (~df["label_folder_matches"]).sum()
        ),
        "metadata_labels_without_folders": sorted(
            metadata_labels - folders
        ),
        "folders_without_metadata_labels": sorted(
            folders - metadata_labels
        ),
        "duplicate_release_path_rows": len(duplicate_paths),
        "problem_rows": len(issues)
    }

    source_counts.to_csv(
        OUT / "source_distribution.csv", index=False
    )

    class_counts.to_csv(
        OUT / "metadata_class_counts.csv", index=False
    )

    issues.to_csv(
        OUT / "metadata_issues.csv", index=False
    )

    duplicate_paths.to_csv(
        OUT / "duplicate_metadata_paths.csv", index=False
    )

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("\nLEAFLENSAI METADATA AUDIT")
    print("=" * 55)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nSource distribution:")
    print(source_counts.to_string(index=False))

    print("\nLargest metadata classes:")
    print(class_counts.head(15).to_string(index=False))

    print(f"\nReports saved in: {OUT}")
    print("Original datasets were not modified.")

if __name__ == "__main__":
    main()
