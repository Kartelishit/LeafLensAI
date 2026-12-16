import os
import argparse
import pandas as pd
import numpy as np

parser = argparse.ArgumentParser(description="LeafLensAI error analysis")
parser.add_argument(
    "--directory",
    default="models/mobilenetv2_baseline"
)
parser.add_argument("--top", type=int, default=20)
args = parser.parse_args()

directory = args.directory

report_path = os.path.join(directory, "test_classification_report.csv")
cm_path = os.path.join(directory, "test_confusion_matrix.csv")
pred_path = os.path.join(directory, "test_predictions.csv")

report = pd.read_csv(report_path, index_col=0)
cm = pd.read_csv(cm_path, index_col=0)
predictions = pd.read_csv(pred_path)

# Keep only individual class rows
class_report = report[
    ~report.index.isin(["accuracy", "macro avg", "weighted avg"])
].copy()

# Sort worst classes by F1
worst_f1 = class_report.sort_values("f1-score").head(args.top)
worst_recall = class_report.sort_values("recall").head(args.top)
lowest_support = class_report.sort_values("support").head(args.top)

worst_f1.to_csv(os.path.join(directory, "worst_classes_f1.csv"))
worst_recall.to_csv(os.path.join(directory, "worst_classes_recall.csv"))
lowest_support.to_csv(os.path.join(directory, "lowest_support_classes.csv"))

# Find most frequently confused class pairs
cm_values = cm.values
labels = list(cm.index)

confusions = []

for i in range(len(labels)):
    for j in range(len(labels)):
        if i != j and cm_values[i, j] > 0:
            confusions.append({
                "true_class": labels[i],
                "predicted_class": labels[j],
                "count": int(cm_values[i, j])
            })

confusions = sorted(
    confusions,
    key=lambda x: x["count"],
    reverse=True
)

confusion_df = pd.DataFrame(confusions)
confusion_df.to_csv(
    os.path.join(directory, "most_confused_pairs.csv"),
    index=False
)

# Find incorrectly classified test images
errors = predictions[predictions["correct"] == False].copy()
errors.to_csv(
    os.path.join(directory, "misclassified_images.csv"),
    index=False
)

print("\n" + "=" * 60)
print("LEAFLENSAI ERROR ANALYSIS")
print("=" * 60)

print("\n--- 20 WORST CLASSES BY F1 ---")
print(worst_f1.to_string())

print("\n--- 20 WORST CLASSES BY RECALL ---")
print(worst_recall.to_string())

print("\n--- 20 LOWEST SUPPORT CLASSES ---")
print(lowest_support.to_string())

print("\n--- TOP 20 CONFUSIONS ---")
print(confusion_df.head(20).to_string(index=False))

print(f"\nTotal test errors: {len(errors)}")
print(f"Total test images: {len(predictions)}")

print("\nSaved analysis files:")
print("worst_classes_f1.csv")
print("worst_classes_recall.csv")
print("lowest_support_classes.csv")
print("most_confused_pairs.csv")
print("misclassified_images.csv")

print("\nERROR ANALYSIS COMPLETE")
