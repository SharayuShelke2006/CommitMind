
import json
import re

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

# Load labelled dataset
with open("dataset/commitment_dataset.json", "r", encoding="utf-8") as file:
    data = json.load(file)


# Simple rule-based baseline
def predict_commitment(message):

    patterns = [
        r"\bi'll\b",
        r"\bi will\b",
        r"\bi promise\b",
        r"\bi'm going to\b",
        r"\bi am going to\b",
        r"\bi can\b"
    ]

    message = message.lower()

    for pattern in patterns:
        if re.search(pattern, message):
            return 1

    return 0


# Actual labels
y_true = [item["is_commitment"] for item in data]

# Predicted labels
y_pred = [
    predict_commitment(item["message"])
    for item in data
]


# Evaluation metrics
print("\nCOMMITMIND EVALUATION RESULTS")
print("=" * 40)

print("Accuracy:", accuracy_score(y_true, y_pred))
print("Precision:", precision_score(y_true, y_pred, zero_division=0))
print("Recall:", recall_score(y_true, y_pred, zero_division=0))
print("F1 Score:", f1_score(y_true, y_pred, zero_division=0))

print("\nCONFUSION MATRIX")
print(confusion_matrix(y_true, y_pred))

print("\nCLASSIFICATION REPORT")
print(classification_report(
    y_true,
    y_pred,
    target_names=["Not a Commitment", "Commitment"],
    zero_division=0
))


# Display individual predictions
print("\nINDIVIDUAL PREDICTIONS")
print("=" * 40)

for item, prediction in zip(data, y_pred):
    print("Message:", item["message"])
    print("Actual:", item["is_commitment"])
    print("Predicted:", prediction)
    print("-" * 30)
