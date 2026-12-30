"""Complaint assignment and staff status-update services."""

from __future__ import annotations

from typing import Any, Mapping

from app.extensions import db
from app.models.assignment import Assignment
from app.models.complaint import ALLOWED_STATUSES, Complaint
from app.models.complaint_history import ComplaintHistory
from app.models.staff import Staff
from app.services.complaint_service import ServiceError, parse_pagination

STAFF_ALLOWED_STATUSES = ("In Progress", "Resolved")


def assign_complaint_to_staff(
    complaint_id: str,
    admin_staff: Staff,
    payload: Mapping[str, Any],
) -> dict[str, object]:
    """Assign a complaint to a department Staff member and record history."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise ServiceError("Complaint not found.", 404)

    raw_staff_id = payload.get("staff_id")
    try:
        staff_id = int(raw_staff_id)
    except (TypeError, ValueError) as exc:
        raise ServiceError("Field 'staff_id' is required and must be an integer.", 400) from exc

    target_staff = db.session.get(Staff, staff_id)
    if target_staff is None:
        raise ServiceError("Target staff member not found.", 404)

    if target_staff.role != "Staff":
        raise ServiceError("Complaints can only be assigned to users with role 'Staff'.", 400)

    if target_staff.department_id != complaint.department_id:
        raise ServiceError(
            "Staff member does not belong to the complaint's assigned department. "
            "Override the complaint category/department first if needed.",
            400,
        )

    existing = Assignment.query.filter_by(
        complaint_id=complaint.complaint_id, staff_id=target_staff.staff_id
    ).first()
    if existing is not None:
        raise ServiceError("Complaint is already assigned to this staff member.", 409)

    remarks = payload.get("remarks")
    note = (
        remarks.strip()
        if isinstance(remarks, str) and remarks.strip()
        else f"Assigned to {target_staff.name}."
    )

    old_status = complaint.status
    new_status = "Assigned" if complaint.status == "Pending" else complaint.status
    complaint.status = new_status

    assignment = Assignment(
        complaint_id=complaint.complaint_id,
        staff_id=target_staff.staff_id,
    )
    history_entry = ComplaintHistory(
        complaint_id=complaint.complaint_id,
        updated_by=admin_staff.staff_id,
        old_status=old_status,
        new_status=new_status,
        remarks=note,
    )

    try:
        db.session.add(assignment)
        db.session.add(history_entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "assignment": assignment.to_dict(),
        "complaint": complaint.to_dict(include_details=True),
    }


def list_complaints_for_staff(
    staff_member: Staff,
    args: Mapping[str, Any],
) -> dict[str, object]:
    """List only complaints explicitly assigned to the logged-in staff member."""
    page, per_page = parse_pagination(args)

    query = (
        Complaint.query.join(
            Assignment, Assignment.complaint_id == Complaint.complaint_id
        )
        .filter(Assignment.staff_id == staff_member.staff_id)
    )

    status = args.get("status")
    if status:
        status = status.strip()
        if status not in ALLOWED_STATUSES:
            raise ServiceError(
                f"Invalid status filter. Allowed: {', '.join(ALLOWED_STATUSES)}.", 400
            )
        query = query.filter(Complaint.status == status)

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


def update_staff_complaint_status(
    complaint_id: str,
    staff_member: Staff,
    payload: Mapping[str, Any],
) -> dict[str, object]:
    """Update status to In Progress or Resolved for a complaint assigned to this staff."""
    complaint = db.session.get(Complaint, complaint_id)
    if complaint is None:
        raise ServiceError("Complaint not found.", 404)

    assignment = Assignment.query.filter_by(
        complaint_id=complaint.complaint_id,
        staff_id=staff_member.staff_id,
    ).first()
    if assignment is None:
        raise ServiceError(
            "You are not authorized to access or update complaints assigned to other staff.",
            403,
        )

    raw_status = payload.get("status")
    if not isinstance(raw_status, str) or raw_status.strip() not in STAFF_ALLOWED_STATUSES:
        raise ServiceError(
            "Field 'status' must be either 'In Progress' or 'Resolved'.", 400
        )
    new_status = raw_status.strip()

    raw_remarks = payload.get("remarks")
    remarks = raw_remarks.strip() if isinstance(raw_remarks, str) else ""
    if new_status == "Resolved" and not remarks:
        raise ServiceError("Resolution 'remarks' are required when marking Resolved.", 400)

    old_status = complaint.status
    if old_status == "Resolved" and new_status == "In Progress":
        raise ServiceError("Cannot reopen a resolved complaint to 'In Progress'.", 400)

    complaint.status = new_status
    history_entry = ComplaintHistory(
        complaint_id=complaint.complaint_id,
        updated_by=staff_member.staff_id,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks or f"Status updated to {new_status}.",
    )

    try:
        db.session.add(history_entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return complaint.to_dict(include_details=True)
