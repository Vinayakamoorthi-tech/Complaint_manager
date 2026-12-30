"""Tests for public complaint submission, image validation, and verified tracking."""

from __future__ import annotations

import io
from pathlib import Path


def test_submit_complaint_json_success(client, network_complaint_payload):
    resp = client.post("/api/complaints", json=network_complaint_payload)
    assert resp.status_code == 201
    data = resp.get_json()

    assert data["complaint_id"].startswith("CMP-")
    assert data["status"] == "Pending"
    assert data["predicted_category"] == "Network"
    assert data["predicted_priority"] == "High"
    assert data["recommended_department"] == "IT Support"
    assert 0.0 <= data["category_confidence"] <= 1.0
    assert 0.0 <= data["priority_confidence"] <= 1.0
    assert isinstance(data["needs_review"], bool)
    assert data["image_path"] is None


def test_submit_complaint_with_valid_image(
    app, client, network_complaint_payload, make_png_bytes
):
    form_data = dict(network_complaint_payload)
    form_data["image"] = (make_png_bytes(), "router.png")

    resp = client.post(
        "/api/complaints",
        data=form_data,
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    image_path = resp.get_json()["image_path"]
    assert image_path is not None and image_path.endswith(".png")
    assert (Path(app.config["UPLOAD_FOLDER"]) / image_path).is_file()


def test_submit_complaint_rejects_bad_image(client, network_complaint_payload):
    form_bad_ext = dict(network_complaint_payload)
    form_bad_ext["image"] = (io.BytesIO(b"hello"), "notes.txt")
    resp1 = client.post(
        "/api/complaints",
        data=form_bad_ext,
        content_type="multipart/form-data",
    )
    assert resp1.status_code == 400

    form_spoofed = dict(network_complaint_payload)
    form_spoofed["image"] = (io.BytesIO(b"not-a-real-png"), "fake.png")
    resp2 = client.post(
        "/api/complaints",
        data=form_spoofed,
        content_type="multipart/form-data",
    )
    assert resp2.status_code == 400


def test_submit_complaint_validation_errors(client, network_complaint_payload):
    # Missing required field
    missing = dict(network_complaint_payload)
    missing.pop("title")
    assert client.post("/api/complaints", json=missing).status_code == 400

    # Invalid email
    bad_email = dict(network_complaint_payload, student_email="not-an-email")
    assert client.post("/api/complaints", json=bad_email).status_code == 400

    # Too-short description
    short_desc = dict(network_complaint_payload, description="hi")
    assert client.post("/api/complaints", json=short_desc).status_code == 400


def test_low_confidence_flags_needs_review(app, client, network_complaint_payload):
    app.config["AI_CONFIDENCE_THRESHOLD"] = 0.9999
    resp = client.post("/api/complaints", json=network_complaint_payload)
    assert resp.status_code == 201
    assert resp.get_json()["needs_review"] is True


def test_complaint_tracking_requires_matching_email(client, network_complaint_payload):
    create_resp = client.post("/api/complaints", json=network_complaint_payload)
    cid = create_resp.get_json()["complaint_id"]

    # Matching email (case-insensitive) succeeds
    ok = client.get(
        "/api/complaints/track",
        query_string={"complaint_id": cid, "email": "ASHA.KUMAR@college.edu"},
    )
    assert ok.status_code == 200
    body = ok.get_json()
    assert body["complaint_id"] == cid
    assert body["status"] == "Pending"
    assert len(body["history"]) == 1
    assert "student_email" not in body

    # Wrong email is denied identically to missing ID
    wrong = client.get(
        "/api/complaints/track",
        query_string={"complaint_id": cid, "email": "other@college.edu"},
    )
    missing = client.get(
        "/api/complaints/track",
        query_string={"complaint_id": "CMP-00000000-DEADBEEF", "email": "other@college.edu"},
    )
    assert wrong.status_code == 404
    assert missing.status_code == 404
    assert wrong.get_json() == missing.get_json()

    # Missing verification parameters rejected
    assert client.get("/api/complaints/track", query_string={"complaint_id": cid}).status_code == 400


def test_no_student_registration_route(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "student@college.edu", "password": "Password123!"},
    )
    assert resp.status_code == 404
