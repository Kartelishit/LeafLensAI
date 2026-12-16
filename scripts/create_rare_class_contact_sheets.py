import pandas as pd
from pathlib import Path
from PIL import Image, ImageDraw
import math

MANIFEST = Path("prepared_data/splits/model_manifest_v3.csv")
OUTPUT = Path("reports/rare_class_visual_review")
OUTPUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(MANIFEST)

# Only training data
train = df[df["split"] == "train"].copy()

# Identify classes with fewer than 50 training images
counts = train.groupby("label").size()
rare_labels = counts[counts < 50].sort_values()

print("=" * 65)
print("LEAFLENSAI RARE CLASS VISUAL REVIEW")
print("=" * 65)

print("Rare classes:", len(rare_labels))
print("Training images in these classes:", rare_labels.sum())

# Settings
THUMB_SIZE = (180, 180)
CELL_WIDTH = 220
CELL_HEIGHT = 230
COLS = 4
MAX_IMAGES_PER_CLASS = 16

index_records = []

for class_number, (label, count) in enumerate(rare_labels.items(), 1):

    class_df = train[train["label"] == label]

    # Deterministic sample selection
    class_df = class_df.sample(
        n=min(MAX_IMAGES_PER_CLASS, len(class_df)),
        random_state=42
    )

    rows = math.ceil(len(class_df) / COLS)

    sheet = Image.new(
        "RGB",
        (COLS * CELL_WIDTH, rows * CELL_HEIGHT),
        "white"
    )

    draw = ImageDraw.Draw(sheet)

    for i, row in enumerate(class_df.itertuples(index=False)):

        path = Path.cwd() / row.model_image_path

        try:
            img = Image.open(path).convert("RGB")
            img.thumbnail(THUMB_SIZE)

            x = (i % COLS) * CELL_WIDTH
            y = (i // COLS) * CELL_HEIGHT

            # Center image in cell
            img_x = x + (CELL_WIDTH - img.width) // 2
            img_y = y + 5

            sheet.paste(img, (img_x, img_y))

            filename = Path(row.model_image_path).name

            draw.text(
                (x + 5, y + 190),
                filename[:30],
                fill="black"
            )

            index_records.append({
                "label": label,
                "image_path": row.model_image_path,
                "filename": filename,
                "split": row.split,
            })

        except Exception as e:
            print("Image error:", path, e)

    # Filename-safe output
    safe_label = "".join(
        c if c.isalnum() or c in "-_" else "_"
        for c in label
    )

    output_file = OUTPUT / f"{class_number:03d}_{safe_label}.jpg"
    sheet.save(output_file, quality=90)

    print(
        f"[{class_number}/{len(rare_labels)}] "
        f"{label} | {count} images | saved"
    )

# Save index
pd.DataFrame(index_records).to_csv(
    OUTPUT / "review_image_index.csv",
    index=False
)

pd.DataFrame({
    "label": rare_labels.index,
    "train_images": rare_labels.values
}).to_csv(
    OUTPUT / "rare_class_counts.csv",
    index=False
)

print("\n" + "=" * 65)
print("CONTACT SHEETS CREATED")
print("=" * 65)

print("Classes:", len(rare_labels))
print("Output:", OUTPUT)
print("Index:", OUTPUT / "review_image_index.csv")
print("\nVISUAL REVIEW SET COMPLETE")
