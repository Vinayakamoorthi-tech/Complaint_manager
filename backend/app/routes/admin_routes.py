"""Admin-only complaint management, review, assignment, and analytics routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.assignment_service import assign_complaint_to_staff
from app.services.auth_service import get_current_staff, role_required
from app.services.complaint_service import (
    get_admin_analytics,
    get_complaint_for_admin,
    list_complaints_for_admin,
    review_complaint,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/complaints")
@role_required("Admin")
def list_complaints():
    """List complaints with optional filtering and pagination."""
    return jsonify(list_complaints_for_admin(request.args)), 200


@admin_bp.get("/complaints/<string:complaint_id>")
@role_required("Admin")
def get_complaint(complaint_id: str):
    """Retrieve complete complaint details, AI scores, assignments, and history."""
    return jsonify(get_complaint_for_admin(complaint_id)), 200


@admin_bp.put("/complaints/<string:complaint_id>/assign")
@role_required("Admin")
def assign_complaint(complaint_id: str):
    """Assign a complaint to a department Staff member."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    admin_staff = get_current_staff()
    result = assign_complaint_to_staff(complaint_id, admin_staff, payload)
    return jsonify(result), 200


@admin_bp.put("/complaints/<string:complaint_id>/review")
@role_required("Admin")
def override_prediction(complaint_id: str):
    """Allow Admin to override AI category, priority, or department predictions."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    admin_staff = get_current_staff()
    result = review_complaint(complaint_id, admin_staff, payload)
    return jsonify(result), 200


@admin_bp.get("/analytics")
@role_required("Admin")
def analytics():
    """Return aggregate complaint metrics for the Admin dashboard."""
    return jsonify(get_admin_analytics()), 200
