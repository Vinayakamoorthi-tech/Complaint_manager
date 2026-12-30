"""Tests for AI category classifier, priority predictor, department mapper, and missing models."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app, seed_departments
from app.ai.classifier import predict_category
from app.ai.department_mapper import get_recommended_department
from app.ai.priority_predictor import predict_priority
from app.extensions import db
from app.models.complaint import ALLOWED_CATEGORIES, ALLOWED_PRIORITIES


def test_health_endpoint_reports_models_loaded(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json() == {"status": "ok", "models_loaded": True}


def test_category_prediction_valid_output(app):
    with app.app_context():
        result = predict_category(
            "Wi-Fi and wired internet are unavailable across the campus network."
        )
        assert result["category"] in ALLOWED_CATEGORIES
        assert result["category"] == "Network"
        assert 0.0 <= result["confidence"] <= 1.0
        assert set(result["probabilities"].keys()) == set(ALLOWED_CATEGORIES)
        assert pytest.approx(sum(result["probabilities"].values()), abs=0.01) == 1.0


def test_priority_prediction_valid_output(app):
    with app.app_context():
        result = predict_priority(
            "Sparks are coming from an electrical switchboard and students are nearby."
        )
        assert result["priority"] in ALLOWED_PRIORITIES
        assert result["priority"] == "High"
        assert 0.0 <= result["confidence"] <= 1.0
        assert set(result["probabilities"].keys()) == set(ALLOWED_PRIORITIES)
        assert pytest.approx(sum(result["probabilities"].values()), abs=0.01) == 1.0


def test_department_mapper():
    assert get_recommended_department("Network") == "IT Support"
    assert get_recommended_department("Electrical") == "Electrical Maintenance"
    assert get_recommended_department("Infrastructure") == "Civil Maintenance"
    assert get_recommended_department("Cleanliness") == "Housekeeping"
    assert get_recommended_department("Other") == "General Administration"

    with pytest.raises(ValueError):
        get_recommended_department("UnknownCategory")


def test_missing_models_return_503_not_hardcoded_predictions(
    tmp_path: Path, network_complaint_payload
):
    missing_dir = tmp_path / "no_models_here"
    app = create_app(
        config_name="testing",
        config_overrides={
            "ML_MODELS_DIR": str(missing_dir),
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        },
    )
    with app.app_context():
        db.create_all()
        seed_departments()
        client = app.test_client()

        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.get_json()["models_loaded"] is False

        resp = client.post("/api/complaints", json=network_complaint_payload)
        assert resp.status_code == 503
        assert "missing" in resp.get_json()["error"].lower()

        db.session.remove()
        db.drop_all()
