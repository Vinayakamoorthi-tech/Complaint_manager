"""Dataset loading, text normalization, and leakage-free splitting utilities."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

ML_DIR = Path(__file__).resolve().parent
DEFAULT_DATASET_PATH = ML_DIR / "dataset" / "smart_complaints_training_dataset.csv"

REQUIRED_COLUMNS = (
    "complaint_id",
    "complaint_text",
    "category",
    "priority",
    "department",
)

TEMPLATE_PREFIXES = (
    "this issue was noticed today:",
    "i would like to report that",
    "please help:",
    "kindly look into this:",
    "students are reporting that",
)

TEMPLATE_SUFFIXES = (
    "kindly assign the responsible team.",
    "this is affecting students.",
    "please resolve it.",
    "the issue is still continuing.",
)

_WHITESPACE_RE = re.compile(r"\s+")
_WIFI_RE = re.compile(r"\bwi[\s-]+fi\b", re.IGNORECASE)
_NON_PRINTABLE_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(text: str) -> str:
    """Normalize complaint text consistently for training and inference.

    Preserves negation and urgency words (e.g., 'not', 'no', 'cannot', 'all')
    that carry strong signal for priority prediction.
    """
    if not isinstance(text, str):
        return ""
    cleaned = _NON_PRINTABLE_RE.sub(" ", text)
    cleaned = cleaned.lower().strip()
    cleaned = _WIFI_RE.sub("wifi", cleaned)
    cleaned = cleaned.replace(": please ", ": ").replace("that please ", "that ")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def extract_core_template(text: str) -> str:
    """Strip known synthetic wrapper phrases purely for leakage-free grouping."""
    core = clean_text(text)
    for prefix in TEMPLATE_PREFIXES:
        if core.startswith(prefix):
            core = core[len(prefix) :].strip()
            break
    for suffix in TEMPLATE_SUFFIXES:
        if core.endswith(suffix):
            core = core[: -len(suffix)].strip()
            break
    return core


def load_dataset(csv_path: str | Path = DEFAULT_DATASET_PATH) -> pd.DataFrame:
    """Load and validate the complaint training CSV dataset."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Training dataset not found at '{path}'. "
            "Place smart_complaints_training_dataset.csv inside ml/dataset/."
        )

    df = pd.read_csv(path, encoding="utf-8-sig")
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Dataset is missing required columns: {', '.join(missing_cols)}"
        )

    df = df.copy()
    for col in REQUIRED_COLUMNS:
        df[col] = df[col].astype(str).str.strip()

    empty_mask = (
        df["complaint_text"].eq("")
        | df["category"].eq("")
        | df["priority"].eq("")
        | df["department"].eq("")
        | df["complaint_text"].str.lower().eq("nan")
    )
    if empty_mask.any():
        df = df.loc[~empty_mask].reset_index(drop=True)

    if df.empty:
        raise ValueError("Dataset contains no usable rows after validation.")

    df["clean_text"] = df["complaint_text"].map(clean_text)
    df["template_group"] = df["complaint_text"].map(extract_core_template)
    return df


def stratified_group_split(
    df: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataset so no core complaint template appears in both train and test.

    Balances test templates across every (category, priority) stratum when
    each stratum contains multiple distinct template groups.
    """
    if not (0.0 < test_size < 1.0):
        raise ValueError("test_size must be between 0 and 1.")

    rng = np.random.default_rng(random_state)
    test_groups: set[str] = set()

    for _, stratum in df.groupby(["category", "priority"], sort=True):
        groups = sorted(stratum["template_group"].unique())
        if len(groups) < 2:
            raise ValueError(
                "Each (category, priority) stratum needs at least 2 distinct template "
                "groups for a leakage-free group split."
            )
        shuffled = list(rng.permutation(groups))
        n_test = max(1, int(round(len(groups) * test_size)))
        n_test = min(n_test, len(groups) - 1)
        test_groups.update(shuffled[:n_test])

    test_mask = df["template_group"].isin(test_groups)
    train_df = df.loc[~test_mask].reset_index(drop=True)
    test_df = df.loc[test_mask].reset_index(drop=True)
    return train_df, test_df


def stratified_group_kfold_splits(
    df: pd.DataFrame,
    n_splits: int = 5,
    random_state: int = 42,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Build balanced template-disjoint folds across (category, priority) strata."""
    if n_splits < 2:
        raise ValueError("n_splits must be at least 2.")

    rng = np.random.default_rng(random_state)
    group_to_fold: dict[str, int] = {}

    for _, stratum in df.groupby(["category", "priority"], sort=True):
        groups = sorted(stratum["template_group"].unique())
        if len(groups) < n_splits:
            raise ValueError(
                f"Stratum has only {len(groups)} template groups, fewer than n_splits={n_splits}."
            )
        shuffled = list(rng.permutation(groups))
        for idx, group in enumerate(shuffled):
            group_to_fold[group] = idx % n_splits

    folds = df["template_group"].map(group_to_fold).to_numpy()
    indices = np.arange(len(df))
    splits: list[tuple[np.ndarray, np.ndarray]] = []
    for fold_id in range(n_splits):
        val_idx = indices[folds == fold_id]
        train_idx = indices[folds != fold_id]
        splits.append((train_idx, val_idx))
    return splits


def build_department_mapping(df: pd.DataFrame) -> dict[str, str]:
    """Derive category -> department mapping from the dataset and verify 1:1 consistency."""
    mapping: dict[str, str] = {}
    for category, group in df.groupby("category", sort=True):
        depts = sorted(group["department"].unique())
        if len(depts) != 1:
            raise ValueError(
                f"Category '{category}' maps to multiple departments: {depts}"
            )
        mapping[str(category)] = str(depts[0])
    return mapping
