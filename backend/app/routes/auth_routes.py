"""Authentication routes strictly for Admin and Department Staff."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.auth_service import AuthError, authenticate_staff

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    """Verify Admin or Staff credentials and issue a JWT access token."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    try:
        token, staff = authenticate_staff(payload.get("email"), payload.get("password"))
    except AuthError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return (
        jsonify(
            {
                "access_token": token,
                "token_type": "Bearer",
                "role": staff.role,
                "user": staff.to_dict(),
            }
        ),
        200,
    )
