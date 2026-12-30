"""Train and evaluate separate TF-IDF + Logistic Regression models.

Models trained:
  1. Category classifier: Network, Electrical, Infrastructure, Cleanliness, Other
  2. Priority predictor: Low, Medium, High

Evaluation avoids template leakage by fitting vectorizers strictly on training
folds and grouping splits by core complaint template.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from evaluate_model import compute_metrics
from preprocess import (
    DEFAULT_DATASET_PATH,
    ML_DIR,
    build_department_mapping,
    load_dataset,
    stratified_group_kfold_splits,
    stratified_group_split,
)

DEFAULT_MODELS_DIR = ML_DIR / "models"
CATEGORY_LABELS = ("Cleanliness", "Electrical", "Infrastructure", "Network", "Other")
PRIORITY_LABELS = ("Low", "Medium", "High")


def build_pipeline(random_state: int = 42, c_value: float = 2.0) -> Pipeline:
    """Create a TF-IDF + Logistic Regression classification pipeline."""
    return Pipeline(
        steps=[
            (
                "tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    min_df=1,
                    max_features=5000,
                    strip_accents="unicode",
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    C=c_value,
                    max_iter=1000,
                    class_weight="balanced",
                    random_state=random_state,
                ),
            ),
        ]
    )


def _evaluate_group_cv(
    df,
    target_col: str,
    labels: tuple[str, ...],
    splits: list[tuple[np.ndarray, np.ndarray]],
    random_state: int,
) -> dict[str, object]:
    """Run leakage-free cross-validation across template-disjoint folds."""
    y_true_all: list[str] = []
    y_pred_all: list[str] = []
    fold_accuracies: list[float] = []

    texts = df["clean_text"].to_numpy()
    targets = df[target_col].to_numpy()

    for train_idx, val_idx in splits:
        pipe = build_pipeline(random_state=random_state)
        # Vectorizer is fit strictly on the training fold.
        pipe.fit(texts[train_idx], targets[train_idx])
        preds = pipe.predict(texts[val_idx])
        y_true_all.extend(targets[val_idx].tolist())
        y_pred_all.extend(preds.tolist())
        fold_accuracies.append(round(float(accuracy_score(targets[val_idx], preds)), 4))

    metrics = compute_metrics(y_true_all, y_pred_all, labels=labels)
    metrics["fold_accuracies"] = fold_accuracies
    metrics["mean_fold_accuracy"] = round(float(np.mean(fold_accuracies)), 4)
    metrics["std_fold_accuracy"] = round(float(np.std(fold_accuracies)), 4)
    return metrics


def train_and_save(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    models_dir: Path = DEFAULT_MODELS_DIR,
    test_size: float = 0.2,
    random_state: int = 42,
    refit_full: bool = True,
) -> dict[str, object]:
    """Execute training, leakage-free evaluation, and Joblib artifact saving."""
    df = load_dataset(dataset_path)
    dept_mapping = build_department_mapping(df)

    # 1. Held-out template-disjoint stratified group split.
    train_df, test_df = stratified_group_split(
        df, test_size=test_size, random_state=random_state
    )
    assert set(train_df["template_group"]).isdisjoint(set(test_df["template_group"]))

    cat_eval_pipe = build_pipeline(random_state=random_state)
    cat_eval_pipe.fit(train_df["clean_text"], train_df["category"])
    cat_test_pred = cat_eval_pipe.predict(test_df["clean_text"])
    cat_heldout = compute_metrics(
        test_df["category"], cat_test_pred, labels=CATEGORY_LABELS
    )

    pri_eval_pipe = build_pipeline(random_state=random_state)
    pri_eval_pipe.fit(train_df["clean_text"], train_df["priority"])
    pri_test_pred = pri_eval_pipe.predict(test_df["clean_text"])
    pri_heldout = compute_metrics(
        test_df["priority"], pri_test_pred, labels=PRIORITY_LABELS
    )

    # 2. 5-fold template-disjoint cross-validation.
    cv_splits = stratified_group_kfold_splits(
        df, n_splits=5, random_state=random_state
    )
    cat_cv = _evaluate_group_cv(df, "category", CATEGORY_LABELS, cv_splits, random_state)
    pri_cv = _evaluate_group_cv(df, "priority", PRIORITY_LABELS, cv_splits, random_state)

    # 3. Diagnostic random split (strictly for transparency about template overlap).
    diag_train, diag_test = train_test_split(
        df,
        test_size=test_size,
        random_state=random_state,
        stratify=df["category"] + "|" + df["priority"],
    )
    diag_cat = build_pipeline(random_state=random_state).fit(
        diag_train["clean_text"], diag_train["category"]
    )
    diag_pri = build_pipeline(random_state=random_state).fit(
        diag_train["clean_text"], diag_train["priority"]
    )
    diag_cat_acc = float(
        accuracy_score(diag_test["category"], diag_cat.predict(diag_test["clean_text"]))
    )
    diag_pri_acc = float(
        accuracy_score(diag_test["priority"], diag_pri.predict(diag_test["clean_text"]))
    )

    # 4. Save deployment pipelines (optionally refit on full data after evaluation).
    if refit_full:
        category_artifact = build_pipeline(random_state=random_state).fit(
            df["clean_text"], df["category"]
        )
        priority_artifact = build_pipeline(random_state=random_state).fit(
            df["clean_text"], df["priority"]
        )
        artifact_fit_label = "full_dataset_after_group_cv_evaluation"
    else:
        category_artifact = cat_eval_pipe
        priority_artifact = pri_eval_pipe
        artifact_fit_label = "train_split_only"

    models_dir.mkdir(parents=True, exist_ok=True)
    cat_model_path = models_dir / "category_model.joblib"
    pri_model_path = models_dir / "priority_model.joblib"
    metrics_path = models_dir / "evaluation_metrics.json"

    joblib.dump(category_artifact, cat_model_path)
    joblib.dump(priority_artifact, pri_model_path)

    metrics_bundle: dict[str, object] = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "model_version": "1.0.0",
        "algorithm": "TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True) + LogisticRegression(class_weight='balanced', C=2.0)",
        "reported_metrics_fit": "train_split_only_and_5fold_group_cv_no_template_leakage",
        "deployment_artifact_fit": artifact_fit_label,
        "dataset_summary": {
            "dataset_path": str(dataset_path.name),
            "total_rows": int(len(df)),
            "unique_core_templates": int(df["template_group"].nunique()),
            "train_rows_heldout_split": int(len(train_df)),
            "test_rows_heldout_split": int(len(test_df)),
            "train_templates": int(train_df["template_group"].nunique()),
            "test_templates": int(test_df["template_group"].nunique()),
            "category_counts": {k: int(v) for k, v in df["category"].value_counts().sort_index().items()},
            "priority_counts": {k: int(v) for k, v in df["priority"].value_counts().sort_index().items()},
            "department_mapping": dept_mapping,
        },
        "heldout_group_split": {
            "category": cat_heldout,
            "priority": pri_heldout,
        },
        "group_cv_5fold": {
            "category": cat_cv,
            "priority": pri_cv,
        },
        "diagnostic_random_split": {
            "category_accuracy": round(diag_cat_acc, 4),
            "priority_accuracy": round(diag_pri_acc, 4),
            "note": (
                "Random row-level split places identical core complaint templates in both "
                "train and test sets. Use heldout_group_split and group_cv_5fold for "
                "realistic generalization metrics on unseen complaints."
            ),
        },
    }

    metrics_path.write_text(json.dumps(metrics_bundle, indent=2), encoding="utf-8")
    return metrics_bundle


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train complaint category and priority ML models."
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to smart_complaints_training_dataset.csv.",
    )
    parser.add_argument(
        "--models-dir",
        type=Path,
        default=DEFAULT_MODELS_DIR,
        help="Output directory for Joblib models and metrics JSON.",
    )
    parser.add_argument(
        "--test-size",
        type=float,
        default=0.2,
        help="Fraction of core templates per stratum held out for testing.",
    )
    parser.add_argument(
        "--random-state",
        type=int,
        default=42,
        help="Random seed for reproducible splits and model training.",
    )
    parser.add_argument(
        "--no-refit-full",
        action="store_true",
        help="Save the train-split-only pipelines instead of refitting on all templates after evaluation.",
    )
    args = parser.parse_args()

    bundle = train_and_save(
        dataset_path=args.data,
        models_dir=args.models_dir,
        test_size=args.test_size,
        random_state=args.random_state,
        refit_full=not args.no_refit_full,
    )

    print("Training complete. Artifacts saved to:", args.models_dir)
    print(
        "Held-out group split (no template leakage): "
        f"Category Acc={bundle['heldout_group_split']['category']['accuracy']:.4f}, "
        f"F1={bundle['heldout_group_split']['category']['f1_macro']:.4f} | "
        f"Priority Acc={bundle['heldout_group_split']['priority']['accuracy']:.4f}, "
        f"F1={bundle['heldout_group_split']['priority']['f1_macro']:.4f}"
    )
    print(
        "5-Fold stratified group CV (no template leakage): "
        f"Category Acc={bundle['group_cv_5fold']['category']['mean_fold_accuracy']:.4f} "
        f"(±{bundle['group_cv_5fold']['category']['std_fold_accuracy']:.4f}) | "
        f"Priority Acc={bundle['group_cv_5fold']['priority']['mean_fold_accuracy']:.4f} "
        f"(±{bundle['group_cv_5fold']['priority']['std_fold_accuracy']:.4f})"
    )


if __name__ == "__main__":
    main()
