"""Public complaint submission and verified tracking routes (no student login)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.complaint_service import (
    ServiceError,
    submit_complaint,
    track_complaint,
)

complaint_bp = Blueprint("complaints", __name__, url_prefix="/api/complaints")


@complaint_bp.post("")
def create_complaint():
    """Submit a new complaint publicly and run AI classification."""
    if request.mimetype == "multipart/form-data":
        payload = request.form.to_dict()
        image_file = request.files.get("image")
    else:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Request body must be valid JSON or multipart/form-data."}), 400
        image_file = None

    result = submit_complaint(payload, image_file=image_file)
    return jsonify(result), 201


@complaint_bp.get("/track")
def track_complaint_status():
    """Track a single complaint after verifying tracking ID and student email."""
    complaint_id = request.args.get("complaint_id")
    email = request.args.get("email")
    try:
        result = track_complaint(complaint_id, email)
    except ServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    return jsonify(result), 200
