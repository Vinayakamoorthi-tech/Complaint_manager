"""Authentication and role-based authorization services for Admin and Staff only."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import jsonify
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    verify_jwt_in_request,
)

from app.extensions import db
from app.models.staff import Staff


class AuthError(Exception):
    """Domain authentication error mapped to a safe HTTP response."""

    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def authenticate_staff(email: str | None, password: str | None) -> tuple[str, Staff]:
    """Authenticate an Admin or Staff user and return a signed JWT and user record."""
    normalized_email = (email or "").strip().lower()
    raw_password = password or ""

    if not normalized_email or not raw_password:
        raise AuthError("Email and password are required.", status_code=400)

    staff = Staff.query.filter_by(email=normalized_email).first()
    if staff is None or not staff.check_password(raw_password):
        raise AuthError("Invalid email or password.", status_code=401)

    access_token = create_access_token(
        identity=str(staff.staff_id),
        additional_claims={
            "role": staff.role,
            "department_id": staff.department_id,
        },
    )
    return access_token, staff


def get_current_staff() -> Staff | None:
    """Resolve the currently authenticated Staff/Admin record from the JWT."""
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        staff_id = int(identity)
    except (TypeError, ValueError):
        return None
    return db.session.get(Staff, staff_id)


def role_required(*allowed_roles: str) -> Callable[..., Any]:
    """Protect routes with JWT verification and strict database-backed role checks."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            verify_jwt_in_request()
            claims = get_jwt()
            staff = get_current_staff()

            if staff is None:
                return jsonify({"error": "Authenticated account no longer exists."}), 401

            if claims.get("role") != staff.role or staff.role not in allowed_roles:
                return jsonify({"error": "Insufficient permissions for this action."}), 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator
