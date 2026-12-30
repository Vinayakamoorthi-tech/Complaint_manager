"""Complaint priority predictor backed by the loaded scikit-learn pipeline."""

from __future__ import annotations

from app.ai.model_loader import get_loaded_models, normalize_text


def predict_priority(text: str) -> dict[str, object]:
    """Predict complaint priority (Low, Medium, High) and confidence score."""
    cleaned = normalize_text(text)
    if not cleaned:
        raise ValueError("Complaint text must not be empty for priority prediction.")

    bundle = get_loaded_models()
    model = bundle.priority_model

    probas = model.predict_proba([cleaned])[0]
    classes = [str(cls) for cls in model.classes_]
    best_idx = int(probas.argmax())
    probabilities = {
        cls: round(float(prob), 4) for cls, prob in zip(classes, probas)
    }

    return {
        "priority": classes[best_idx],
        "confidence": round(float(probas[best_idx]), 4),
        "probabilities": probabilities,
    }
