import os
import json
import argparse
import numpy as np
import pandas as pd
import tensorflow as tf
import matplotlib.pyplot as plt

from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score
)

parser = argparse.ArgumentParser(description="Reusable LeafLensAI model evaluator")
parser.add_argument(
    "--model",
    default="models/mobilenetv2_baseline/best_model.keras"
)
parser.add_argument(
    "--manifest",
    default="prepared_data/splits/model_manifest.csv"
)
parser.add_argument(
    "--class-map",
    default="models/mobilenetv2_baseline/class_indices.json"
)
parser.add_argument("--batch-size", type=int, default=32)
parser.add_argument("--output", default=None)

args = parser.parse_args()

ROOT = os.getcwd()

model_path = os.path.join(ROOT, args.model)
manifest_path = os.path.join(ROOT, args.manifest)
class_map_path = os.path.join(ROOT, args.class_map)

output_dir = args.output or os.path.dirname(model_path)
os.makedirs(output_dir, exist_ok=True)

print("\nLoading model...")
model = tf.keras.models.load_model(model_path)

print("Loading manifest...")
df = pd.read_csv(manifest_path)
df = df[df["split"] == "test"].copy()

if len(df) == 0:
    raise ValueError("No test samples found in manifest!")

with open(class_map_path, "r") as f:
    class_indices = json.load(f)

# Convert class map into index-to-class mapping
idx_to_class = {int(v): k for k, v in class_indices.items()}
num_classes = len(idx_to_class)

print(f"Test samples: {len(df)}")
print(f"Model classes: {num_classes}")

# Resolve image paths
paths = [
    os.path.join(ROOT, p)
    for p in df["model_image_path"].astype(str)
]

labels = np.array([
    class_indices[label]
    for label in df["label"]
], dtype=np.int32)

# Verify image paths
missing = [p for p in paths if not os.path.exists(p)]
if missing:
    print(f"Missing files: {len(missing)}")
    print("Example:", missing[0])
    raise FileNotFoundError("Missing test images. Evaluation stopped.")

# Efficient TensorFlow input pipeline
def load_image(path, label):
    image = tf.io.read_file(path)
    image = tf.io.decode_image(
        image,
        channels=3,
        expand_animations=False
    )
    image.set_shape([None, None, 3])
    image = tf.image.resize(image, [224, 224])
    image = tf.cast(image, tf.float32)
    return image, label

path_ds = tf.data.Dataset.from_tensor_slices(paths)
label_ds = tf.data.Dataset.from_tensor_slices(labels)

dataset = tf.data.Dataset.zip((path_ds, label_ds))
dataset = dataset.map(
    load_image,
    num_parallel_calls=tf.data.AUTOTUNE
)
dataset = dataset.batch(args.batch_size).prefetch(tf.data.AUTOTUNE)

print("\nPredicting on untouched test set...")
predictions = model.predict(dataset, verbose=1)

predicted_indices = np.argmax(predictions, axis=1)
top5_indices = np.argsort(predictions, axis=1)[:, -5:][:, ::-1]

top1_accuracy = accuracy_score(labels, predicted_indices)
top5_accuracy = np.mean([
    labels[i] in top5_indices[i]
    for i in range(len(labels))
])

print("\nGenerating metrics...")
report = classification_report(
    labels,
    predicted_indices,
    labels=list(range(num_classes)),
    target_names=[idx_to_class[i] for i in range(num_classes)],
    output_dict=True,
    zero_division=0
)

cm = confusion_matrix(
    labels,
    predicted_indices,
    labels=list(range(num_classes))
)

# Save classification report
report_df = pd.DataFrame(report).transpose()
report_df.to_csv(
    os.path.join(output_dir, "test_classification_report.csv")
)

# Save confusion matrix
cm_df = pd.DataFrame(
    cm,
    index=[idx_to_class[i] for i in range(num_classes)],
    columns=[idx_to_class[i] for i in range(num_classes)]
)
cm_df.to_csv(os.path.join(output_dir, "test_confusion_matrix.csv"))

# Save summary metrics
metrics = {
    "test_samples": int(len(labels)),
    "num_classes": int(num_classes),
    "top1_accuracy": float(top1_accuracy),
    "top5_accuracy": float(top5_accuracy),
    "macro_precision": float(report["macro avg"]["precision"]),
    "macro_recall": float(report["macro avg"]["recall"]),
    "macro_f1": float(report["macro avg"]["f1-score"]),
    "weighted_precision": float(report["weighted avg"]["precision"]),
    "weighted_recall": float(report["weighted avg"]["recall"]),
    "weighted_f1": float(report["weighted avg"]["f1-score"])
}

with open(os.path.join(output_dir, "test_metrics.json"), "w") as f:
    json.dump(metrics, f, indent=4)

# Save predictions
prediction_df = df.copy()
prediction_df["true_index"] = labels
prediction_df["predicted_index"] = predicted_indices
prediction_df["predicted_label"] = [
    idx_to_class[i] for i in predicted_indices
]
prediction_df["correct"] = predicted_indices == labels
prediction_df["top5_labels"] = [
    "|".join(idx_to_class[int(i)] for i in row)
    for row in top5_indices
]

prediction_df.to_csv(
    os.path.join(output_dir, "test_predictions.csv"),
    index=False
)

# Save a confusion matrix visualization
plt.figure(figsize=(20, 20))
plt.imshow(cm, interpolation="nearest")
plt.title("LeafLensAI Test Confusion Matrix")
plt.xlabel("Predicted class")
plt.ylabel("True class")
plt.colorbar()
plt.tight_layout()
plt.savefig(
    os.path.join(output_dir, "test_confusion_matrix.png"),
    dpi=200
)
plt.close()

# Print results
print("\n" + "=" * 60)
print("LEAFLENSAI TEST EVALUATION")
print("=" * 60)

for key, value in metrics.items():
    if "accuracy" in key or "precision" in key or "recall" in key or "f1" in key:
        print(f"{key}: {value:.4f}")
    else:
        print(f"{key}: {value}")

print("\nSaved evaluation files to:", output_dir)
print("\nTEST EVALUATION COMPLETE")
