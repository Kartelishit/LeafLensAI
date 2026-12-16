
from pathlib import Path
import json
import random

import numpy as np
import pandas as pd
import tensorflow as tf

# ============================================================
# LEAFLENSAI - MOBILENETV2 BASELINE TRAINING
# TensorFlow 2.16.2 | Apple Silicon | TensorFlow Metal
# ============================================================

ROOT = Path.home() / "LeafLensAI"

MANIFEST = ROOT / "prepared_data/splits/model_manifest_v3.csv"
MODEL_DIR = ROOT / "models/mobilenetv2_v3"
LOG_DIR = ROOT / "logs"

IMAGE_SIZE = (224, 224)
BATCH_SIZE = 16
EPOCHS = 10
SEED = 42
SHUFFLE_BUFFER = 12000

AUTOTUNE = tf.data.AUTOTUNE

# ------------------------------------------------------------
# Reproducibility
# ------------------------------------------------------------

random.seed(SEED)
np.random.seed(SEED)
tf.keras.utils.set_random_seed(SEED)

# ------------------------------------------------------------
# Dataset loading
# ------------------------------------------------------------

def load_manifest():
    if not MANIFEST.is_file():
        raise FileNotFoundError(MANIFEST)

    df = pd.read_csv(MANIFEST)

    required = {"model_image_path", "label", "split"}

    if not required.issubset(df.columns):
        raise ValueError("Manifest is missing required columns.")

    if df[["model_image_path", "label", "split"]].isna().any().any():
        raise ValueError("Manifest contains missing training fields.")

    if df["model_image_path"].duplicated().any():
        raise ValueError("Duplicate image paths detected.")

    if set(df["split"].unique()) != {"train", "validation", "test"}:
        raise ValueError("Unexpected split names.")

    return df


def build_class_mapping(df):
    classes = sorted(df["label"].astype(str).unique())

    class_to_index = {
        name: index
        for index, name in enumerate(classes)
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    mapping_path = MODEL_DIR / "class_indices.json"

    mapping_path.write_text(
        json.dumps(class_to_index, indent=4),
        encoding="utf-8"
    )

    return class_to_index


def calculate_class_weights(train_df, class_to_index):
    counts = (
        train_df["label"]
        .value_counts()
        .reindex(class_to_index.keys())
        .astype(float)
    )

    # Square-root inverse frequency is less aggressive
    # than ordinary inverse-frequency weighting.
    median_count = float(counts.median())

    weights = np.sqrt(median_count / counts)

    # Clip extreme weights to avoid overemphasizing
    # classes represented by only one or two samples.
    weights = weights.clip(lower=0.5, upper=3.0)

    # Normalize to mean sample weight approximately 1.
    mean_weight = float(
        (weights * counts).sum() / counts.sum()
    )

    weights = weights / mean_weight

    return tf.constant(
        weights.to_numpy(dtype=np.float32),
        dtype=tf.float32
    )


# ------------------------------------------------------------
# TensorFlow input pipeline
# ------------------------------------------------------------

def decode_and_resize(path, label):
    image_bytes = tf.io.read_file(path)

    image = tf.io.decode_jpeg(
        image_bytes,
        channels=3
    )

    image = tf.image.resize(
        image,
        IMAGE_SIZE,
        antialias=True
    )

    image = tf.cast(image, tf.float32)

    return image, label


def make_dataset(
    dataframe,
    class_to_index,
    training=False,
    class_weights=None
):
    paths = [
        str(ROOT / path)
        for path in dataframe["model_image_path"]
    ]

    unknown = set(dataframe["label"]) - set(class_to_index)

    if unknown:
        raise ValueError(f"Unknown labels: {unknown}")

    labels = np.array(
        [
            class_to_index[label]
            for label in dataframe["label"]
        ],
        dtype=np.int32
    )

    dataset = tf.data.Dataset.from_tensor_slices(
        (paths, labels)
    )

    if training:
        dataset = dataset.shuffle(
            buffer_size=min(SHUFFLE_BUFFER, len(paths)),
            seed=SEED,
            reshuffle_each_iteration=True
        )

    dataset = dataset.map(
        decode_and_resize,
        num_parallel_calls=AUTOTUNE
    )

    dataset = dataset.batch(
        BATCH_SIZE,
        drop_remainder=False
    )

    if training and class_weights is not None:
        dataset = dataset.map(
            lambda x, y: (
                x,
                y,
                tf.gather(class_weights, y)
            ),
            num_parallel_calls=AUTOTUNE
        )

    return dataset.prefetch(AUTOTUNE)


# ------------------------------------------------------------
# Model architecture
# ------------------------------------------------------------

def build_model(number_of_classes):
    augmentation = tf.keras.Sequential(
        [
            tf.keras.layers.RandomFlip(
                mode="horizontal_and_vertical"
            ),
            tf.keras.layers.RandomRotation(
                factor=0.08
            ),
            tf.keras.layers.RandomZoom(
                height_factor=0.10,
                width_factor=0.10
            ),
            tf.keras.layers.RandomContrast(
                factor=0.10
            ),
        ],
        name="data_augmentation"
    )

    backbone = tf.keras.applications.MobileNetV2(
        input_shape=(*IMAGE_SIZE, 3),
        include_top=False,
        weights="imagenet"
    )

    backbone.trainable = False

    inputs = tf.keras.Input(
        shape=(*IMAGE_SIZE, 3),
        name="leaf_image"
    )

    x = augmentation(inputs)

    x = tf.keras.applications.mobilenet_v2.preprocess_input(x)

    x = backbone(
        x,
        training=False
    )

    x = tf.keras.layers.GlobalAveragePooling2D()(x)

    x = tf.keras.layers.Dropout(0.35)(x)

    outputs = tf.keras.layers.Dense(
        number_of_classes,
        activation="softmax",
        name="disease_predictions"
    )(x)

    model = tf.keras.Model(
        inputs=inputs,
        outputs=outputs,
        name="LeafLensAI_MobileNetV2"
    )

    model.compile(
        optimizer=tf.keras.optimizers.Adam(
            learning_rate=3e-4
        ),
        loss=tf.keras.losses.SparseCategoricalCrossentropy(),
        metrics=[
            tf.keras.metrics.SparseCategoricalAccuracy(
                name="accuracy"
            ),
            tf.keras.metrics.SparseTopKCategoricalAccuracy(
                k=5,
                name="top5_accuracy"
            )
        ]
    )

    return model, backbone


# ------------------------------------------------------------
# Training callbacks
# ------------------------------------------------------------

def create_callbacks():
    class ResumeCheckpoint(tf.keras.callbacks.Callback):
        def on_epoch_end(self, epoch, logs=None):
            checkpoint_path = MODEL_DIR / "last_checkpoint.keras"
            state_path = MODEL_DIR / "resume_state.json"

            self.model.save(checkpoint_path)

            temp_state = MODEL_DIR / "resume_state.tmp"
            temp_state.write_text(
                json.dumps({"last_completed_epoch": epoch + 1}, indent=4),
                encoding="utf-8"
            )
            temp_state.replace(state_path)

            print(f"\\nResume checkpoint saved after epoch {epoch + 1}.")

    return [
        tf.keras.callbacks.ModelCheckpoint(
            filepath=str(MODEL_DIR / "best_model.keras"),
            monitor="val_loss",
            save_best_only=True,
            mode="min",
            verbose=1
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.3,
            patience=1,
            min_lr=1e-6,
            verbose=1
        ),
        ResumeCheckpoint(),
        tf.keras.callbacks.CSVLogger(
            str(LOG_DIR / "mobilenetv2_v3_training.csv"),
            append=True
        ),
        tf.keras.callbacks.TerminateOnNaN(),
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=2,
            min_delta=0.0005,
            restore_best_weights=False,
            verbose=1
        )
    ]


# ------------------------------------------------------------
# Main training procedure
# ------------------------------------------------------------

def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 65)
    print("       LEAFLENSAI MOBILENETV2 TRAINING")
    print("=" * 65)

    # Verify GPU
    gpus = tf.config.list_physical_devices("GPU")

    print("\nTensorFlow:", tf.__version__)
    print("Available GPUs:", gpus)

    if not gpus:
        raise RuntimeError("GPU unavailable. Training stopped.")

    # Load manifest
    df = load_manifest()

    train_df = df[df["split"] == "train"].copy()
    val_df = df[df["split"] == "validation"].copy()

    class_to_index = build_class_mapping(df)

    number_of_classes = len(class_to_index)

    print("\nTRAINING CONFIGURATION")
    print("Training images:", len(train_df))
    print("Validation images:", len(val_df))
    print("Number of classes:", number_of_classes)
    print("Image size:", IMAGE_SIZE)
    print("Batch size:", BATCH_SIZE)
    print("Epochs:", EPOCHS)

    # Check image paths before training.
    train_paths = train_df["model_image_path"].map(
        lambda path: (ROOT / path).is_file()
    )

    val_paths = val_df["model_image_path"].map(
        lambda path: (ROOT / path).is_file()
    )

    if not train_paths.all() or not val_paths.all():
        raise FileNotFoundError("Missing training/validation images.")

    # Build pipelines.
    class_weights = calculate_class_weights(
        train_df,
        class_to_index
    )

    train_ds = make_dataset(
        train_df,
        class_to_index,
        training=True,
        class_weights=class_weights
    )

    val_ds = make_dataset(
        val_df,
        class_to_index,
        training=False
    )

    checkpoint_path = MODEL_DIR / "last_checkpoint.keras"
    resume_state_path = MODEL_DIR / "resume_state.json"
    initial_epoch = 0

    if checkpoint_path.exists() and resume_state_path.exists():
        resume_state = json.loads(
            resume_state_path.read_text(encoding="utf-8")
        )
        initial_epoch = resume_state["last_completed_epoch"]
        print(f"\nResuming from completed epoch {initial_epoch}...")
        model = tf.keras.models.load_model(checkpoint_path)
        backbone = None
    else:
        print("\nBuilding MobileNetV2 from scratch...")
        model, backbone = build_model(number_of_classes)

    model.summary()

    config = {
        "architecture": "MobileNetV2",
        "pretrained_weights": "ImageNet",
        "classes": number_of_classes,
        "input_size": list(IMAGE_SIZE),
        "batch_size": BATCH_SIZE,
        "epochs": EPOCHS,
        "seed": SEED,
        "optimizer": "Adam",
        "initial_learning_rate": 3e-4,
        "backbone_trainable": False,
        "augmentation": [
            "random_horizontal_vertical_flip",
            "random_rotation",
            "random_zoom",
            "random_contrast"
        ],
        "class_weighting": "clipped_square_root_inverse_frequency",
        "test_set_used": False
    }

    (MODEL_DIR / "training_config.json").write_text(
        json.dumps(config, indent=4),
        encoding="utf-8"
    )

    print("\nStarting frozen-backbone training...")
    print("The internal test set will remain untouched.")

    history = model.fit(
        train_ds,
        validation_data=val_ds,
        initial_epoch=initial_epoch,
        epochs=EPOCHS,
        callbacks=create_callbacks(),
        verbose=1
    )

    # Save history.
    history_path = MODEL_DIR / "history.json"

    history_path.write_text(
        json.dumps(
            {
                key: [float(v) for v in values]
                for key, values in history.history.items()
            },
            indent=4
        ),
        encoding="utf-8"
    )

    # Save latest model separately.
    model.save(MODEL_DIR / "last_epoch_model.keras")

    print("\n" + "=" * 65)
    print("LEAFLENSAI BASELINE TRAINING FINISHED")
    print("=" * 65)

    best_val_loss = min(history.history["val_loss"])
    best_val_accuracy = max(history.history["val_accuracy"])

    print(f"Best validation loss: {best_val_loss:.4f}")
    print(f"Best validation accuracy: {best_val_accuracy:.4f}")

    print("\nSaved files:")
    print(MODEL_DIR / "best_model.keras")
    print(MODEL_DIR / "last_epoch_model.keras")
    print(MODEL_DIR / "class_indices.json")
    print(MODEL_DIR / "history.json")

    print("\nNext: inspect learning curves, then fine-tune.")


if __name__ == "__main__":
    main()

