"""Evaluation helpers and CLI report for trained complaint ML models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

import joblib
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from preprocess import clean_text

ML_DIR = Path(__file__).resolve().parent
DEFAULT_MODELS_DIR = ML_DIR / "models"


def compute_metrics(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    labels: Sequence[str],
) -> dict[str, object]:
    """Compute full classification metrics, report, and labeled confusion matrix."""
    ordered_labels = list(labels)
    cm = confusion_matrix(y_true, y_pred, labels=ordered_labels)
    report_dict = classification_report(
        y_true,
        y_pred,
        labels=ordered_labels,
        output_dict=True,
        zero_division=0,
    )
    report_text = classification_report(
        y_true,
        y_pred,
        labels=ordered_labels,
        zero_division=0,
    )
    return {
        "labels": ordered_labels,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(
            float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
            4,
        ),
        "recall_macro": round(
            float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
            4,
        ),
        "f1_macro": round(
            float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
            4,
        ),
        "precision_weighted": round(
            float(precision_score(y_true, y_pred, average="weighted", zero_division=0)),
            4,
        ),
        "recall_weighted": round(
            float(recall_score(y_true, y_pred, average="weighted", zero_division=0)),
            4,
        ),
        "f1_weighted": round(
            float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
            4,
        ),
        "confusion_matrix": cm.tolist(),
        "classification_report": report_dict,
        "classification_report_text": report_text,
    }


def _print_task_block(title: str, metrics: dict[str, object]) -> None:
    print(f"\n=== {title} ===")
    print(
        f"Accuracy: {metrics['accuracy']:.4f} | "
        f"Macro F1: {metrics['f1_macro']:.4f} | "
        f"Macro Precision: {metrics['precision_macro']:.4f} | "
        f"Macro Recall: {metrics['recall_macro']:.4f}"
    )
    print(f"Labels: {metrics['labels']}")
    print("Confusion Matrix (rows=true, cols=pred):")
    for row in metrics["confusion_matrix"]:
        print(f"  {row}")
    print("\nClassification Report:")
    print(metrics["classification_report_text"])


def run_evaluation_report(models_dir: Path = DEFAULT_MODELS_DIR) -> None:
    """Display saved leakage-free metrics and verify serialized models load."""
    metrics_path = models_dir / "evaluation_metrics.json"
    cat_path = models_dir / "category_model.joblib"
    pri_path = models_dir / "priority_model.joblib"

    for required in (metrics_path, cat_path, pri_path):
        if not required.is_file():
            raise FileNotFoundError(
                f"Missing '{required}'. Run 'python ml/train_model.py' first."
            )

    bundle = json.loads(metrics_path.read_text(encoding="utf-8"))
    print("Dataset Summary:", json.dumps(bundle["dataset_summary"], indent=2))
    print(f"Reported Metrics Fit Strategy: {bundle['reported_metrics_fit']}")
    print(f"Deployment Artifact Fit: {bundle['deployment_artifact_fit']}")

    _print_task_block(
        "Category Classifier (Held-out Group Split - No Template Leakage)",
        bundle["heldout_group_split"]["category"],
    )
    _print_task_block(
        "Priority Predictor (Held-out Group Split - No Template Leakage)",
        bundle["heldout_group_split"]["priority"],
    )
    _print_task_block(
        "Category Classifier (5-Fold Stratified Group CV)",
        bundle["group_cv_5fold"]["category"],
    )
    _print_task_block(
        "Priority Predictor (5-Fold Stratified Group CV)",
        bundle["group_cv_5fold"]["priority"],
    )

    if "diagnostic_random_split" in bundle:
        diag = bundle["diagnostic_random_split"]
        print("\n=== Diagnostic Random Split (CONTAINS TEMPLATE LEAKAGE - DO NOT USE AS REAL SCORE) ===")
        print(
            f"Category Accuracy: {diag['category_accuracy']:.4f} | "
            f"Priority Accuracy: {diag['priority_accuracy']:.4f}"
        )
        print(f"Note: {diag['note']}")

    # Sanity-check that saved models load and predict on unseen phrasing.
    cat_model = joblib.load(cat_path)
    pri_model = joblib.load(pri_path)
    samples = [
        "Short circuit and smoke inside electrical box in room 201",
        "Campus internet router is completely offline during exam",
        "Broken stair railing could injure students",
        "Dustbin near canteen needs emptying",
    ]
    print("\n=== Smoke-Test Predictions on Unseen Phrasing ===")
    for text in samples:
        cleaned = clean_text(text)
        cat_proba = cat_model.predict_proba([cleaned])[0]
        pri_proba = pri_model.predict_proba([cleaned])[0]
        cat_idx = int(cat_proba.argmax())
        pri_idx = int(pri_proba.argmax())
        print(
            f"  Text: {text}\n"
            f"    -> Category: {cat_model.classes_[cat_idx]} ({cat_proba[cat_idx]:.3f}) | "
            f"Priority: {pri_model.classes_[pri_idx]} ({pri_proba[pri_idx]:.3f})"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate saved complaint classification and priority models."
    )
    parser.add_argument(
        "--models-dir",
        type=Path,
        default=DEFAULT_MODELS_DIR,
        help="Directory containing saved .joblib models and evaluation_metrics.json.",
    )
    args = parser.parse_args()
    run_evaluation_report(args.models_dir)


if __name__ == "__main__":
    main()
