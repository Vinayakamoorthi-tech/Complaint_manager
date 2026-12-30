"""Model loading utilities that load trained Joblib artifacts once at startup."""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
from flask import Flask, current_app

logger = logging.getLogger(__name__)

# Ensure repo root is importable so ml.preprocess stays the single text-cleaning source.
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from ml.preprocess import clean_text  # noqa: E402


class ModelNotLoadedError(RuntimeError):
    """Raised when required ML model files are unavailable or failed to load."""


@dataclass(frozen=True)
class ModelBundle:
    """In-memory container for trained complaint ML pipelines and metadata."""

    category_model: Any
    priority_model: Any
    metadata: dict[str, Any]
    models_dir: Path


def normalize_text(text: str) -> str:
    """Normalize input complaint text using the exact training preprocessor."""
    return clean_text(text)


def load_models(models_dir: str | Path) -> ModelBundle:
    """Load category and priority Joblib pipelines from disk."""
    directory = Path(models_dir)
    category_path = directory / "category_model.joblib"
    priority_path = directory / "priority_model.joblib"
    metrics_path = directory / "evaluation_metrics.json"

    missing = [
        str(path) for path in (category_path, priority_path) if not path.is_file()
    ]
    if missing:
        raise ModelNotLoadedError(
            "Trained ML model files are missing: "
            + ", ".join(missing)
            + ". Run 'python ml/train_model.py' before submitting complaints."
        )

    try:
        category_model = joblib.load(category_path)
        priority_model = joblib.load(priority_path)
    except Exception as exc:  # pragma: no cover - defensive corruption guard
        raise ModelNotLoadedError(
            f"Failed to load ML model artifacts from '{directory}': {exc}"
        ) from exc

    metadata: dict[str, Any] = {}
    if metrics_path.is_file():
        try:
            metadata = json.loads(metrics_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Could not parse evaluation metadata '%s': %s", metrics_path, exc)

    return ModelBundle(
        category_model=category_model,
        priority_model=priority_model,
        metadata=metadata,
        models_dir=directory,
    )


def init_ai_models(app: Flask) -> None:
    """Load ML models once during Flask application startup."""
    models_dir = app.config["ML_MODELS_DIR"]
    require_on_startup = bool(app.config.get("REQUIRE_MODELS_ON_STARTUP", False))

    try:
        bundle = load_models(models_dir)
        app.extensions["ai_models"] = bundle
        app.extensions["ai_models_error"] = None
        logger.info("Loaded ML models from '%s'.", bundle.models_dir)
    except ModelNotLoadedError as exc:
        app.extensions["ai_models"] = None
        app.extensions["ai_models_error"] = str(exc)
        logger.error("AI models unavailable at startup: %s", exc)
        if require_on_startup:
            raise


def get_loaded_models() -> ModelBundle:
    """Return the startup-loaded ModelBundle or raise ModelNotLoadedError."""
    bundle = current_app.extensions.get("ai_models")
    if bundle is None:
        error_detail = current_app.extensions.get("ai_models_error")
        raise ModelNotLoadedError(
            error_detail
            or "AI models are not loaded. Train models with 'python ml/train_model.py'."
        )
    return bundle
