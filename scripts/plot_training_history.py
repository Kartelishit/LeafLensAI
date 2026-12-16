import json
import os
import sys
import matplotlib.pyplot as plt

history_path = sys.argv[1] if len(sys.argv) > 1 else \
    "models/mobilenetv2_baseline/history.json"

with open(history_path, "r") as f:
    history = json.load(f)

if "history" in history:
    history = history["history"]

epochs = range(1, len(history["loss"]) + 1)
output_dir = os.path.dirname(history_path)
plot_path = os.path.join(output_dir, "learning_curves.png")

fig, axes = plt.subplots(1, 3, figsize=(18, 5))

# Accuracy
axes[0].plot(epochs, history["accuracy"], marker="o", label="Training")
axes[0].plot(epochs, history["val_accuracy"], marker="o", label="Validation")
axes[0].set_title("Accuracy")
axes[0].set_xlabel("Epoch")
axes[0].legend()
axes[0].grid(True)

# Loss
axes[1].plot(epochs, history["loss"], marker="o", label="Training")
axes[1].plot(epochs, history["val_loss"], marker="o", label="Validation")
axes[1].set_title("Loss")
axes[1].set_xlabel("Epoch")
axes[1].legend()
axes[1].grid(True)

# Top-5 accuracy
axes[2].plot(epochs, history["top5_accuracy"], marker="o", label="Training")
axes[2].plot(epochs, history["val_top5_accuracy"], marker="o", label="Validation")
axes[2].set_title("Top-5 Accuracy")
axes[2].set_xlabel("Epoch")
axes[2].legend()
axes[2].grid(True)

plt.tight_layout()
plt.savefig(plot_path, dpi=200)
print(f"Graph saved: {plot_path}")
plt.show()
