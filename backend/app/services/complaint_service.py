"""Complaint submission, validation, tracking, admin review, and analytics services."""

from __future__ import annotations

import hmac
import re
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from flask import current_app
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.ai.classifier import predict_category
from app.ai.department_mapper import (
    CATEGORY_DEPARTMENT_MAP,
    resolve_department_record,
)
from app.ai.priority_predictor import predict_priority
from app.extensions import db
from app.models.complaint import (
    ALLOWED_CATEGORIES,
    ALLOWED_PRIORITIES,
    ALLOWED_STATUSES,
    Complaint,
)
from app.models.complaint_history import ComplaintHistory
from app.models.department import Department
from app.models.staff import Staff

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class ServiceError(Exception):
    """Structured error carrying an HTTP status code for API handlers."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _validate_required_text(
    data: Mapping[str, Any],
    field: str,
    min_len: int = 1,
    max_len: int = 500,
) -> str:
    raw = data.get(field)
    if not isinstance(raw, str):
        raise ServiceError(f"Field '{field}' is required and must be a string.", 400)
    value = raw.strip()
    if len(value) < min_len:
        raise ServiceError(
            f"Field '{field}' must be at least {min_len} characters long.", 400
        )
    if len(value) > max_len:
        raise ServiceError(
            f"Field '{field}' must not exceed {max_len} characters.", 400
        )
    return value


def validate_email(email: str | None) -> str:
    """Validate and normalize an email address."""
    if not isinstance(email, str):
        raise ServiceError("Field 'student_email' is required and must be a string.", 400)
    value = email.strip().lower()
    if not value or len(value) > 255 or not _EMAIL_RE.match(value):
        raise ServiceError("A valid email address is required.", 400)
    return value


def generate_complaint_id() -> str:
    """Generate a unique, hard-to-guess complaint tracking identifier."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    for _ in range(10):
        candidate = f"CMP-{stamp}-{secrets.token_hex(4).upper()}"
        if db.session.get(Complaint, candidate) is None:
            return candidate
    raise ServiceError("Could not generate a unique complaint ID. Please retry.", 500)


def _save_validated_image(image_file: FileStorage | None) -> tuple[str | None, Path | None]:
    """Validate extension and actual image content, then save with a UUID filename."""
    if image_file is None or not image_file.filename:
        return None, None

    safe_name = secure_filename(image_file.filename)
    if "." not in safe_name:
        raise ServiceError("Uploaded image must have a valid file extension.", 400)

    extension = safe_name.rsplit(".", 1)[1].lower()
    allowed = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    if extension not in allowed:
        raise ServiceError(
            f"Unsupported image type '.{extension}'. Allowed: {', '.join(sorted(allowed))}.",
            400,
        )

    # Confirm actual image bytes rather than trusting the filename extension.
    try:
        image_file.stream.seek(0)
        with Image.open(image_file.stream) as img:
            img.verify()
        image_file.stream.seek(0)
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ServiceError("Uploaded file is not a valid image.", 400) from exc

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}.{extension}"
    destination = upload_dir / stored_filename
    image_file.save(destination)
    return stored_filename, destination


def submit_complaint(
    data: Mapping[str, Any],
    image_file: FileStorage | None = None,
) -> dict[str, object]:
    """Validate input, run AI predictions, persist complaint, and return summary."""
    student_name = _validate_required_text(data, "student_name", min_len=2, max_len=120)
    student_email = validate_email(data.get("student_email"))
    student_department = _validate_required_text(
        data, "student_department", min_len=2, max_len=100
    )
    title = _validate_required_text(data, "title", min_len=3, max_len=200)
    description = _validate_required_text(data, "description", min_len=5, max_len=5000)
    location = _validate_required_text(data, "location", min_len=2, max_len=200)

    # Run ML inference before saving files or opening DB write transactions.
    category_result = predict_category(description)
    priority_result = predict_priority(description)

    predicted_category = str(category_result["category"])
    category_confidence = float(category_result["confidence"])
    predicted_priority = str(priority_result["priority"])
    priority_confidence = float(priority_result["confidence"])

    department = resolve_department_record(predicted_category)

    threshold = float(current_app.config["AI_CONFIDENCE_THRESHOLD"])
    needs_review = (
        category_confidence < threshold or priority_confidence < threshold
    )

    stored_image_name, saved_image_path = _save_validated_image(image_file)
    complaint_id = generate_complaint_id()

    complaint = Complaint(
        complaint_id=complaint_id,
        student_name=student_name,
        student_email=student_email,
        student_department=student_department,
        title=title,
        description=description,
        location=location,
        image_path=stored_image_name,
        category=predicted_category,
        priority=predicted_priority,
        category_confidence=category_confidence,
        priority_confidence=priority_confidence,
        needs_review=needs_review,
        department_id=department.department_id,
        status="Pending",
    )
    initial_history = ComplaintHistory(
        complaint_id=complaint_id,
        updated_by=None,
        old_status=None,
        new_status="Pending",
        remarks="Complaint submitted by student.",
    )

    try:
        db.session.add(complaint)
        db.session.add(initial_history)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if saved_image_path is not None and saved_image_path.is_file():
            saved_image_path.unlink(missing_ok=True)
        raise

    return {
        "complaint_id": complaint.complaint_id,
        "status": complaint.status,
        "predicted_category": complaint.category,
        "category_confidence": complaint.category_confidence,
        "predicted_priority": complaint.priority,
        "priority_confidence": complaint.priority_confidence,
        "recommended_department": department.department_name,
        "needs_review": complaint.needs_review,
        "image_path": complaint.image_path,
        "created_at": complaint.to_dict()["created_at"],
    }


def track_complaint(complaint_id: str | None, email: str | None) -> dict[str, object]:
    """Return complaint status and history only after matching tracking ID and email."""
    clean_id = (complaint_id or "").strip()
    clean_email = (email or "").strip().lower()
    if not clean_id or not clean_email or not _EMAIL_RE.match(clean_email):
        raise ServiceError("Valid 'complaint_id' and 'email' query parameters are required.", 400)

    complaint = db.session.get(Complaint, clean_id)
    if complaint is None or not hmac.compare_digest(
        complaint.student_email.strip().lower(), clean_email
    ):
        # Generic error avoids confirming whether a complaint ID exists.
        raise ServiceError("Complaint not found or verification failed.", 404)

    return complaint.to_tracking_dict()


def parse_pagination(args: Mapping[str, Any]) -> tuple[int, int]:
    """Parse and clamp pagination query parameters."""
    default_per_page = int(current_app.config["DEFAULT_PAGE_SIZE"])
    max_per_page = int(current_app.config["MAX_PAGE_SIZE"])

    try:
        page = int(args.get("page", 1))
        per_page = int(args.get("per_page", default_per_page))
    except (TypeError, ValueError) as exc:
        raise ServiceError("Pagination parameters 'page' and 'per_page' must be integers.", 400) from exc

    if page < 1:
        raise ServiceError("Parameter 'page' must be at least 1.", 400)
    if per_page < 1 or per_page > max_per_page:
        raise ServiceError(
            f"Parameter 'per_page' must be between 1 and {max_per_page}.", 400
        )
    return page, per_page


def list_complaints_for_admin(
    args: Mapping[str, Any],
) -> dict[str, object]:
    """List complaints with optional category, priority, status, and review filters."""
    page, per_page = parse_pagination(args)
    query = Complaint.query

    category = args.get("category")
    if category:
        category = category.strip()
        if category not in ALLOWED_CATEGORIES:
            raise ServiceError(
                f"Invalid category filter. Allowed: {', '.join(ALLOWED_CATEGORIES)}.", 400
            )
        query = query.filter(Complaint.category == category)

    priority = args.get("priority")
    if priority:
        priority = priority.strip()
        if priority not in ALLOWED_PRIORITIES:
            raise ServiceError(
                f"Invalid priority filter. Allowed: {', '.join(ALLOWED_PRIORITIES)}.", 400
            )
        query = query.filter(Complaint.priority == priority)

    status = args.get("status")
    if status:
        status = status.strip()
        if status not in ALLOWED_STATUSES:
            raise ServiceError(
                f"Invalid status filter. Allowed: {', '.join(ALLOWED_STATUSES)}.", 400
            )
        query = query.filter(Complaint.status == status)

    needs_review = args.get("needs_review")
    if needs_review is not None and str(needs_review).strip() != "":
        raw_flag = str(needs_review).strip().lower()
        if raw_flag in {"true", "1", "yes"}:
            query = query.filter(Complaint.needs_review.is_(True))
        elif raw_flag in {"false", "0", "no"}:
            query = query.filter(Complaint.needs_review.is_(False))
        else:
            raise ServiceError("Parameter 'needs_review' must be true or false.", 400)

    pagination = query.order_by(Complaint.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return {
        "items": [item.to_dict() for item in pagination.items],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
        },
    }


def get_complaint_for_admin(complaint_id: str) -> dict[str, object]:
    """Fetch complete complaint details including assignments and history."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise ServiceError("Complaint not found.", 404)
    return complaint.to_dict(include_details=True)


def review_complaint(
    complaint_id: str,
    admin_staff: Staff,
    payload: Mapping[str, Any],
) -> dict[str, object]:
    """Allow Admin to override AI category, priority, or department predictions."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise ServiceError("Complaint not found.", 404)

    new_category = payload.get("category")
    new_priority = payload.get("priority")
    new_department_id = payload.get("department_id")
    remarks = payload.get("remarks")

    if new_category is None and new_priority is None and new_department_id is None:
        raise ServiceError(
            "Provide at least one field to override: 'category', 'priority', or 'department_id'.",
            400,
        )

    changes: list[str] = []

    if new_category is not None:
        if not isinstance(new_category, str) or new_category.strip() not in ALLOWED_CATEGORIES:
            raise ServiceError(
                f"Invalid category. Allowed: {', '.join(ALLOWED_CATEGORIES)}.", 400
            )
        cat_val = new_category.strip()
        if cat_val != complaint.category:
            changes.append(f"category: {complaint.category} -> {cat_val}")
            complaint.category = cat_val
            # Auto-align department unless caller supplied an explicit department_id.
            if new_department_id is None:
                mapped_dept = resolve_department_record(cat_val)
                if mapped_dept.department_id != complaint.department_id:
                    old_dept_name = (
                        complaint.department.department_name
                        if complaint.department
                        else str(complaint.department_id)
                    )
                    changes.append(
                        f"department: {old_dept_name} -> {mapped_dept.department_name}"
                    )
                    complaint.department_id = mapped_dept.department_id

    if new_priority is not None:
        if not isinstance(new_priority, str) or new_priority.strip() not in ALLOWED_PRIORITIES:
            raise ServiceError(
                f"Invalid priority. Allowed: {', '.join(ALLOWED_PRIORITIES)}.", 400
            )
        pri_val = new_priority.strip()
        if pri_val != complaint.priority:
            changes.append(f"priority: {complaint.priority} -> {pri_val}")
            complaint.priority = pri_val

    if new_department_id is not None:
        try:
            dept_id_int = int(new_department_id)
        except (TypeError, ValueError) as exc:
            raise ServiceError("Field 'department_id' must be an integer.", 400) from exc
        department = db.session.get(Department, dept_id_int)
        if department is None:
            raise ServiceError("Specified department does not exist.", 404)
        if dept_id_int != complaint.department_id:
            old_dept_name = (
                complaint.department.department_name
                if complaint.department
                else str(complaint.department_id)
            )
            changes.append(f"department: {old_dept_name} -> {department.department_name}")
            complaint.department_id = dept_id_int

    complaint.needs_review = False

    note_parts = ["Admin AI review completed."]
    if changes:
        note_parts.append("Overrides: " + "; ".join(changes) + ".")
    if isinstance(remarks, str) and remarks.strip():
        note_parts.append(remarks.strip())

    history_entry = ComplaintHistory(
        complaint_id=complaint.complaint_id,
        updated_by=admin_staff.staff_id,
        old_status=complaint.status,
        new_status=complaint.status,
        remarks=" ".join(note_parts),
    )

    try:
        db.session.add(history_entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return complaint.to_dict(include_details=True)


def get_admin_analytics() -> dict[str, object]:
    """Compute aggregate complaint statistics directly in the database."""
    total_complaints = db.session.query(func.count(Complaint.complaint_id)).scalar() or 0

    status_rows = (
        db.session.query(Complaint.status, func.count(Complaint.complaint_id))
        .group_by(Complaint.status)
        .all()
    )
    status_counts = {status: 0 for status in ALLOWED_STATUSES}
    for status, count in status_rows:
        status_counts[status] = int(count)

    category_rows = (
        db.session.query(Complaint.category, func.count(Complaint.complaint_id))
        .group_by(Complaint.category)
        .all()
    )
    category_stats = {category: 0 for category in CATEGORY_DEPARTMENT_MAP}
    for category, count in category_rows:
        category_stats[category] = int(count)

    priority_rows = (
        db.session.query(Complaint.priority, func.count(Complaint.complaint_id))
        .group_by(Complaint.priority)
        .all()
    )
    priority_stats = {priority: 0 for priority in ALLOWED_PRIORITIES}
    for priority, count in priority_rows:
        priority_stats[priority] = int(count)

    needs_review_count = (
        db.session.query(func.count(Complaint.complaint_id))
        .filter(Complaint.needs_review.is_(True))
        .scalar()
        or 0
    )

    return {
        "total_complaints": int(total_complaints),
        "pending_complaints": status_counts["Pending"],
        "assigned_complaints": status_counts["Assigned"],
        "in_progress_complaints": status_counts["In Progress"],
        "resolved_complaints": status_counts["Resolved"],
        "needs_review_complaints": int(needs_review_count),
        "category_statistics": category_stats,
        "priority_statistics": priority_stats,
    }
