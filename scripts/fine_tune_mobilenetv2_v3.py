from pathlib import Path
import json
import random

import numpy as np
import pandas as pd
import tensorflow as tf

# ============================================================
# LEAFLENSAI - MOBILENETV2 V3 FINE-TUNING
# ============================================================

ROOT = Path.home() / "LeafLensAI"
MANIFEST = ROOT / "prepared_data/splits/model_manifest_v3.csv"

SOURCE_MODEL = ROOT / "models/mobilenetv2_v3/best_model.keras"
SOURCE_MAPPING = ROOT / "models/mobilenetv2_v3/class_indices.json"

MODEL_DIR = ROOT / "models/mobilenetv2_v3_finetune"
LOG_DIR = ROOT / "logs"

IMAGE_SIZE = (224, 224)
BATCH_SIZE = 16
EPOCHS = 15
SEED = 42
SHUFFLE_BUFFER = 12000
AUTOTUNE = tf.data.AUTOTUNE

LEARNING_RATE = 1e-5
UNFREEZE_FROM = "block_13_expand"

random.seed(SEED)
np.random.seed(SEED)
tf.keras.utils.set_random_seed(SEED)


# ------------------------------------------------------------
# Dataset
# ------------------------------------------------------------

def load_manifest():
    df = pd.read_csv(MANIFEST)

    required = {"model_image_path", "label", "split"}

    if not required.issubset(df.columns):
        raise ValueError("Manifest missing required columns.")

    if df[["model_image_path", "label", "split"]].isna().any().any():
        raise ValueError("Manifest contains missing values.")

    if set(df["split"].unique()) != {"train", "validation", "test"}:
        raise ValueError("Unexpected split names.")

    return df


def calculate_class_weights(train_df, class_to_index):
    counts = (
        train_df["label"]
        .value_counts()
        .reindex(class_to_index.keys())
        .astype(float)
    )

    median_count = float(counts.median())
    weights = np.power(median_count / counts, 0.75)
    weights = weights.clip(lower=0.5, upper=3.0)

    mean_weight = float((weights * counts).sum() / counts.sum())
    weights = weights / mean_weight

    return tf.constant(
        weights.to_numpy(dtype=np.float32),
        dtype=tf.float32
    )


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

    labels = np.array(
        [class_to_index[label] for label in dataframe["label"]],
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
# Fine-tuning configuration
# ------------------------------------------------------------

def configure_fine_tuning(model):
    backbone = model.get_layer("mobilenetv2_1.00_224")

    backbone.trainable = True

    start_index = None

    for i, layer in enumerate(backbone.layers):
        if layer.name == UNFREEZE_FROM:
            start_index = i
            break

    if start_index is None:
        raise ValueError(
            f"Layer {UNFREEZE_FROM} not found in backbone."
        )

    trainable_count = 0
    frozen_count = 0

    for i, layer in enumerate(backbone.layers):
        should_train = (
            i >= start_index
            and not isinstance(
                layer,
                tf.keras.layers.BatchNormalization
            )
        )

        layer.trainable = should_train

        if should_train:
            trainable_count += 1
        else:
            frozen_count += 1

    model.compile(
        optimizer=tf.keras.optimizers.Adam(
            learning_rate=LEARNING_RATE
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

    print("\nFine-tuning configuration:")
    print("Unfreeze starting layer:", UNFREEZE_FROM)
    print("Trainable backbone layers:", trainable_count)
    print("Frozen backbone layers:", frozen_count)
    print("Learning rate:", LEARNING_RATE)

    return model, backbone


# ------------------------------------------------------------
# Resumable checkpoints and callbacks
# ------------------------------------------------------------

class ResumeCheckpoint(tf.keras.callbacks.Callback):

    def __init__(self, checkpoint_path, state_path):
        super().__init__()
        self.checkpoint_path = checkpoint_path
        self.state_path = state_path

    def on_epoch_end(self, epoch, logs=None):
        self.model.save(self.checkpoint_path)

        state = {
            "last_completed_epoch": epoch + 1
        }

        temp_path = self.state_path.with_suffix(".tmp")

        temp_path.write_text(
            json.dumps(state, indent=4),
            encoding="utf-8"
        )

        temp_path.replace(self.state_path)

        print(
            f"\nCheckpoint saved after epoch {epoch + 1}"
        )


def create_callbacks():

    return [
        ResumeCheckpoint(
            MODEL_DIR / "last_checkpoint.keras",
            MODEL_DIR / "resume_state.json"
        ),

        tf.keras.callbacks.ModelCheckpoint(
            filepath=str(MODEL_DIR / "best_model.keras"),
            monitor="val_loss",
            mode="min",
            save_best_only=True,
            verbose=1
        ),

        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.3,
            patience=1,
            min_delta=0.0005,
            min_lr=1e-7,
            verbose=1
        ),

        tf.keras.callbacks.CSVLogger(
            str(LOG_DIR / "mobilenetv2_v3_finetune.csv"),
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
# Main
# ------------------------------------------------------------

def main():

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 65)
    print("LEAFLENSAI V3 FINE-TUNING")
    print("=" * 65)

    gpus = tf.config.list_physical_devices("GPU")

    print("TensorFlow:", tf.__version__)
    print("GPUs:", gpus)

    if not gpus:
        raise RuntimeError("GPU unavailable. Training stopped.")

    if not SOURCE_MODEL.is_file():
        raise FileNotFoundError(SOURCE_MODEL)

    if not SOURCE_MAPPING.is_file():
        raise FileNotFoundError(SOURCE_MAPPING)

    df = load_manifest()

    train_df = df[df["split"] == "train"].copy()
    val_df = df[df["split"] == "validation"].copy()

    class_to_index = json.loads(
        SOURCE_MAPPING.read_text(encoding="utf-8")
    )

    class_to_index = {
        str(k): int(v)
        for k, v in class_to_index.items()
    }

    if len(class_to_index) != len(set(class_to_index.values())):
        raise ValueError("Invalid class mapping.")

    if len(class_to_index) != 204:
        raise ValueError(
            f"Expected 204 classes, found {len(class_to_index)}."
        )

    print("\nImages:")
    print("Training:", len(train_df))
    print("Validation:", len(val_df))
    print("Classes:", len(class_to_index))

    for dataframe in (train_df, val_df):
        missing = [
            path for path in dataframe["model_image_path"]
            if not (ROOT / path).is_file()
        ]

        if missing:
            raise FileNotFoundError(
                f"Missing image files: {len(missing)}"
            )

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

        state = json.loads(
            resume_state_path.read_text(encoding="utf-8")
        )

        initial_epoch = state["last_completed_epoch"]

        print(
            f"\nResuming fine-tuning from epoch "
            f"{initial_epoch}..."
        )

        model = tf.keras.models.load_model(
            checkpoint_path
        )

        model, backbone = configure_fine_tuning(model)

    else:

        print("\nLoading Phase 1 best model...")

        model = tf.keras.models.load_model(
            SOURCE_MODEL
        )

        model, backbone = configure_fine_tuning(model)

    model.summary()

    config = {
        "phase": "fine_tuning",
        "source_model": str(SOURCE_MODEL),
        "architecture": "MobileNetV2",
        "classes": len(class_to_index),
        "input_size": list(IMAGE_SIZE),
        "batch_size": BATCH_SIZE,
        "maximum_epochs": EPOCHS,
        "learning_rate": LEARNING_RATE,
        "unfreeze_from": UNFREEZE_FROM,
        "batch_normalization_frozen": True,
        "seed": SEED,
        "test_set_used": False
    }

    (MODEL_DIR / "training_config.json").write_text(
        json.dumps(config, indent=4),
        encoding="utf-8"
    )

    print("\nStarting fine-tuning...")
    print("Test set remains untouched.")

    history = model.fit(
        train_ds,
        validation_data=val_ds,
        initial_epoch=initial_epoch,
        epochs=EPOCHS,
        callbacks=create_callbacks(),
        verbose=1
    )

    history_path = MODEL_DIR / "history.json"

    if history_path.exists():
        previous = json.loads(
            history_path.read_text(encoding="utf-8")
        )
    else:
        previous = {}

    for key, values in history.history.items():
        previous.setdefault(key, [])
        previous[key].extend(
            [float(v) for v in values]
        )

    history_path.write_text(
        json.dumps(previous, indent=4),
        encoding="utf-8"
    )

    model.save(
        MODEL_DIR / "last_epoch_model.keras"
    )

    print("\n" + "=" * 65)
    print("FINE-TUNING SESSION FINISHED")
    print("=" * 65)

    if history.history:
        print(
            "Best validation accuracy this session:",
            max(history.history["val_accuracy"])
        )

        print(
            "Best validation loss this session:",
            min(history.history["val_loss"])
        )

    print("\nFiles saved in:")
    print(MODEL_DIR)

    print("\nThe test set has NOT been used.")


if __name__ == "__main__":
    main()
