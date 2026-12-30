"""AI prediction package wrapping trained TF-IDF + Logistic Regression models."""

from app.ai.classifier import predict_category
from app.ai.department_mapper import (
    CATEGORY_DEPARTMENT_MAP,
    get_all_departments,
    get_recommended_department,
    resolve_department_record,
)
from app.ai.model_loader import ModelNotLoadedError, get_loaded_models, init_ai_models
from app.ai.priority_predictor import predict_priority

__all__ = [
    "CATEGORY_DEPARTMENT_MAP",
    "ModelNotLoadedError",
    "get_all_departments",
    "get_loaded_models",
    "get_recommended_department",
    "init_ai_models",
    "predict_category",
    "predict_priority",
    "resolve_department_record",
]
