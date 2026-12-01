import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score
)

ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "dataset" / "commitment_dataset.json"
DEFAULT_OUTPUT_PATH = ROOT / "experiments" / "results" / "latest.json"

_REQUEST_OR_SUGGESTION = re.compile(
    r"\b(?:can you|could you|would you|please|we should|we could|"
    r"let's|how about|perhaps we|maybe we)\b",
    re.IGNORECASE
)
_NONCOMMITMENT = re.compile(
    r"\b(?:won't|will not|can't|cannot|haven't|have not|hasn't|"
    r"didn't|did not|not going to|cancel(?:led|ed)?|call off|"
    r"withdraw(?:ing|n)?)\b",
    re.IGNORECASE
)
_COMMITMENT = re.compile(
    r"\b(?:i'll|i will|i promise|i can|i might|i may|i should|"
    r"i could|i'm going to|i am going to|leave .* to me|"
    r"you can count on me|i'll make sure)\b",
    re.IGNORECASE
)


def predict_commitment(message):
    if _NONCOMMITMENT.search(message):
        return 0
    if _REQUEST_OR_SUGGESTION.search(message):
        return 0
    if re.search(r"\bif\b|\bdepending on\b", message, re.IGNORECASE):
        return 0
    if re.search(r"\b(?:yesterday|last week|last night|already)\b", message, re.IGNORECASE):
        return 0
    return int(bool(_COMMITMENT.search(message)))


def _metrics(y_true, y_pred, elapsed_seconds, sample_count):
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "confusion_matrix": confusion_matrix(
            y_true,
            y_pred,
            labels=[0, 1]
        ).tolist(),
        "classification_report": classification_report(
            y_true,
            y_pred,
            labels=[0, 1],
            target_names=["not_commitment", "commitment"],
            output_dict=True,
            zero_division=0
        ),
        "processing_latency_seconds": elapsed_seconds,
        "average_latency_seconds": (
            elapsed_seconds / sample_count
            if sample_count
            else 0
        )
    }


def _prediction_details(test_data, predictions):
    examples = [
        {
            "id": item["id"],
            "category": item["category"],
            "message": item["message"],
            "actual": item["is_commitment"],
            "predicted": prediction
        }
        for item, prediction in zip(test_data, predictions)
    ]
    return {
        "sample_predictions": examples,
        "error_analysis": {
            "false_positives": [
                item for item in examples
                if item["actual"] == 0 and item["predicted"] == 1
            ],
            "false_negatives": [
                item for item in examples
                if item["actual"] == 1 and item["predicted"] == 0
            ]
        }
    }


def _predict_with_openrouter(item):
    from backend.chat_parser import parse_whatsapp_chat
    from backend.extraction import extract_commitments

    conversation = []
    for index, context_message in enumerate(item.get("context", [])):
        conversation.append(
            f"30/11/26, 10:{index + 10:02d} pm - "
            f"Alex: {context_message}"
        )
    conversation.append(
        "30/11/26, 10:30 pm - Rahul: " + item["message"]
    )
    extracted = extract_commitments(
        parse_whatsapp_chat("\n".join(conversation))
    )
    return int(bool(extracted["commitments"])), extracted["_metadata"]


def run_evaluation(with_llm=False, output_path=None):
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    test_data = [item for item in dataset if item.get("split") == "test"]
    if not test_data:
        raise ValueError("The dataset has no held-out test examples.")

    y_true = [item["is_commitment"] for item in test_data]
    started = time.perf_counter()
    baseline_predictions = [
        predict_commitment(item["message"])
        for item in test_data
    ]
    baseline_elapsed = time.perf_counter() - started

    report = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "dataset_path": str(DATASET_PATH.relative_to(ROOT)),
        "dataset_size": len(dataset),
        "test_size": len(test_data),
        "split": "held-out test split",
        "baseline": {
            "provider": "rule-based",
            "model": None,
            "metrics": _metrics(
                y_true,
                baseline_predictions,
                baseline_elapsed,
                len(test_data)
            ),
            **_prediction_details(test_data, baseline_predictions)
        }
    }

    if with_llm:
        llm_predictions = []
        models = set()
        provider = None
        started = time.perf_counter()
        for item in test_data:
            prediction, metadata = _predict_with_openrouter(item)
            llm_predictions.append(prediction)
            provider = metadata["provider"]
            models.add(metadata["model"])
        llm_elapsed = time.perf_counter() - started

        report["openrouter"] = {
            "provider": provider,
            "models": sorted(models),
            "metrics": _metrics(
                y_true,
                llm_predictions,
                llm_elapsed,
                len(test_data)
            ),
            **_prediction_details(test_data, llm_predictions)
        }

    destination = Path(output_path) if output_path else DEFAULT_OUTPUT_PATH
    if not destination.is_absolute():
        destination = ROOT / destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        report["result_path"] = str(destination.relative_to(ROOT))
    except ValueError:
        report["result_path"] = destination.name
    destination.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate the baseline and optionally OpenRouter."
    )
    parser.add_argument(
        "--with-llm",
        action="store_true",
        help="Run genuine OpenRouter extraction on each held-out example."
    )
    parser.add_argument(
        "--output",
        help="Optional path for the structured JSON report."
    )
    args = parser.parse_args()

    results = run_evaluation(
        with_llm=args.with_llm,
        output_path=args.output
    )
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
