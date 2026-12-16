
from pathlib import Path
import hashlib
import pandas as pd
from PIL import Image, ImageOps
from tqdm import tqdm

ROOT = Path.home() / "LeafLensAI"

MANIFEST = ROOT / "prepared_data/splits/complete_manifest.csv"
IMAGE_AUDIT = ROOT / "reports/image_quality/image_inventory.csv"

OUTPUT = ROOT / "prepared_data/normalized_images"
OUTPUT_MANIFEST = ROOT / "prepared_data/splits/model_manifest.csv"

def main():
    if not MANIFEST.is_file() or not IMAGE_AUDIT.is_file():
        raise FileNotFoundError("Required manifests are missing.")

    manifest = pd.read_csv(MANIFEST)
    audit = pd.read_csv(
        IMAGE_AUDIT,
        usecols=["dataset", "relative_path", "format"]
    )

    agri_audit = audit[
        audit["dataset"] == "Agri-Foundation"
    ]

    format_map = dict(zip(
        agri_audit["relative_path"],
        agri_audit["format"]
    ))

    if manifest["image_path"].duplicated().any():
        raise ValueError("Duplicate image paths in manifest.")

    OUTPUT.mkdir(parents=True, exist_ok=True)

    model_paths = []
    converted = 0
    unchanged = 0
    errors = []

    print("Preparing TensorFlow-compatible image paths...")

    for row in tqdm(
        manifest.itertuples(index=False),
        total=len(manifest),
        unit="images"
    ):
        relative_path = str(row.image_path)
        source_path = ROOT / relative_path
        image_format = str(format_map.get(relative_path, "")).upper()

        if not source_path.is_file():
            errors.append(relative_path)
            model_paths.append("")
            continue

        if image_format in {"JPEG", "JPG"}:
            model_paths.append(relative_path)
            unchanged += 1
            continue

        try:
            file_id = hashlib.sha256(
                relative_path.encode("utf-8")
            ).hexdigest()

            target = OUTPUT / f"{file_id}.jpg"

            if not target.exists():
                with Image.open(source_path) as image:
                    image.seek(0)
                    image = ImageOps.exif_transpose(image)
                    image = image.convert("RGB")

                    image.save(
                        target,
                        format="JPEG",
                        quality=95,
                        optimize=True
                    )

            model_paths.append(
                target.relative_to(ROOT).as_posix()
            )
            converted += 1

        except Exception as exc:
            errors.append(
                f"{relative_path}: {type(exc).__name__}: {exc}"
            )
            model_paths.append("")

    if errors:
        raise RuntimeError(
            f"{len(errors)} files could not be normalized. "
            f"Examples: {errors[:5]}"
        )

    manifest["model_image_path"] = model_paths

    manifest.to_csv(
        OUTPUT_MANIFEST,
        index=False
    )

    print("\nLEAFLENSAI IMAGE NORMALIZATION")
    print("=" * 50)
    print(f"Original JPEG files reused: {unchanged:,}")
    print(f"Non-JPEG files converted: {converted:,}")
    print(f"Total model-ready images: {len(model_paths):,}")
    print(f"Conversion errors: {len(errors)}")
    print(f"\nModel manifest: {OUTPUT_MANIFEST}")
    print("Original images were not modified.")


if __name__ == "__main__":
    main()

