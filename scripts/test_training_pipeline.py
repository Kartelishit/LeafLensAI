
from pathlib import Path
import pandas as pd
import tensorflow as tf

ROOT = Path.home() / "LeafLensAI"
MANIFEST = ROOT / "prepared_data/splits/model_manifest.csv"

IMAGE_SIZE = (224, 224)
BATCH_SIZE = 8
SAMPLES_PER_SPLIT = 16

def main():
    print("=" * 55)
    print("LEAFLENSAI TRAINING PIPELINE TEST")
    print("=" * 55)

    # 1. Verify GPU
    gpus = tf.config.list_physical_devices("GPU")
    print("\nTensorFlow:", tf.__version__)
    print("GPU devices:", gpus)

    if not gpus:
        raise RuntimeError("TensorFlow GPU is unavailable.")

    # 2. Load manifest
    df = pd.read_csv(MANIFEST)

    required = {"model_image_path", "label", "split"}
    if not required.issubset(df.columns):
        raise ValueError("Required manifest columns are missing.")

    if df["model_image_path"].isna().any():
        raise ValueError("Missing image paths.")

    print("\nTotal images:", len(df))
    print("Total classes:", df["label"].nunique())

    # 3. Verify a sample from every split
    for split in ("train", "validation", "test"):
        sample = df[df["split"] == split].head(SAMPLES_PER_SPLIT)

        if sample.empty:
            raise RuntimeError(f"No samples found in {split}.")

        paths = [
            str(ROOT / p)
            for p in sample["model_image_path"]
        ]

        labels = sample["label"].astype(str).tolist()

        missing = [p for p in paths if not Path(p).is_file()]
        if missing:
            raise FileNotFoundError(
                f"Missing files in {split}: {missing[:3]}"
            )

        dataset = tf.data.Dataset.from_tensor_slices(
            (paths, labels)
        )

        def load_image(path, label):
            image_bytes = tf.io.read_file(path)

            image = tf.io.decode_jpeg(
                image_bytes,
                channels=3,
                try_recover_truncated=False
            )

            image = tf.image.resize(image, IMAGE_SIZE)

            image = tf.keras.applications.mobilenet_v2.preprocess_input(
                image
            )

            return image, label

        dataset = (
            dataset
            .map(
                load_image,
                num_parallel_calls=tf.data.AUTOTUNE
            )
            .batch(BATCH_SIZE)
            .prefetch(tf.data.AUTOTUNE)
        )

        images, batch_labels = next(iter(dataset))

        if images.shape[1:] != (224, 224, 3):
            raise RuntimeError(
                f"Unexpected image shape: {images.shape}"
            )

        tf.debugging.assert_all_finite(
            images,
            f"Non-finite image values in {split}"
        )

        print(
            f"{split.upper()}: PASS | "
            f"Batch shape: {images.shape} | "
            f"Labels: {len(batch_labels)}"
        )

    # 4. Verify GPU computation
    with tf.device("/GPU:0"):
        a = tf.random.normal((1024, 1024))
        b = tf.random.normal((1024, 1024))
        result = tf.matmul(a, b)

    # Force computation to complete.
    result.numpy()

    print("\nGPU computation device:", result.device)
    print("GPU matrix multiplication: PASS")

    print("\n" + "=" * 55)
    print("ALL PIPELINE TESTS PASSED")
    print("READY FOR MOBILENETV2 MODEL TRAINING")
    print("=" * 55)


if __name__ == "__main__":
    main()

