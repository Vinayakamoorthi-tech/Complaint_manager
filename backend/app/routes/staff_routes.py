"""Staff-only routes scoped strictly to the logged-in staff member's assignments."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.assignment_service import (
    list_complaints_for_staff,
    update_staff_complaint_status,
)
from app.services.auth_service import get_current_staff, role_required

staff_bp = Blueprint("staff", __name__, url_prefix="/api/staff")


@staff_bp.get("/complaints")
@role_required("Staff")
def list_assigned_complaints():
    """List complaints assigned exclusively to the authenticated Staff member."""
    staff_member = get_current_staff()
    return jsonify(list_complaints_for_staff(staff_member, request.args)), 200


@staff_bp.put("/complaints/<string:complaint_id>/status")
@role_required("Staff")
def update_status(complaint_id: str):
    """Update assigned complaint status to In Progress or Resolved with remarks."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    staff_member = get_current_staff()
    result = update_staff_complaint_status(complaint_id, staff_member, payload)
    return jsonify(result), 200
