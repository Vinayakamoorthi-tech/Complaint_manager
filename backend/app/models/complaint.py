"""Complaint model storing student submissions and AI predictions."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

ALLOWED_CATEGORIES = ("Network", "Electrical", "Infrastructure", "Cleanliness", "Other")
ALLOWED_PRIORITIES = ("Low", "Medium", "High")
ALLOWED_STATUSES = ("Pending", "Assigned", "In Progress", "Resolved")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _format_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


class Complaint(db.Model):
    __tablename__ = "complaints"
    __table_args__ = (
        db.CheckConstraint(
            "category IN ('Network', 'Electrical', 'Infrastructure', 'Cleanliness', 'Other')",
            name="ck_complaint_category",
        ),
        db.CheckConstraint(
            "priority IN ('Low', 'Medium', 'High')",
            name="ck_complaint_priority",
        ),
        db.CheckConstraint(
            "status IN ('Pending', 'Assigned', 'In Progress', 'Resolved')",
            name="ck_complaint_status",
        ),
    )

    complaint_id = db.Column(db.String(32), primary_key=True)
    student_name = db.Column(db.String(120), nullable=False)
    student_email = db.Column(db.String(255), nullable=False, index=True)
    student_department = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    image_path = db.Column(db.String(500), nullable=True)

    category = db.Column(db.String(50), nullable=False, index=True)
    priority = db.Column(db.String(20), nullable=False, index=True)
    category_confidence = db.Column(db.Float, nullable=True)
    priority_confidence = db.Column(db.Float, nullable=True)
    needs_review = db.Column(db.Boolean, nullable=False, default=False, index=True)

    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    department = db.relationship("Department", back_populates="complaints")
    assignments = db.relationship(
        "Assignment",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="Assignment.assigned_at.desc()",
    )
    history = db.relationship(
        "ComplaintHistory",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintHistory.updated_at.asc()",
    )

    def to_dict(self, include_details: bool = False) -> dict[str, object]:
        data: dict[str, object] = {
            "complaint_id": self.complaint_id,
            "student_name": self.student_name,
            "student_email": self.student_email,
            "student_department": self.student_department,
            "title": self.title,
            "description": self.description,
            "location": self.location,
            "image_path": self.image_path,
            "category": self.category,
            "priority": self.priority,
            "category_confidence": self.category_confidence,
            "priority_confidence": self.priority_confidence,
            "needs_review": self.needs_review,
            "department_id": self.department_id,
            "department_name": self.department.department_name if self.department else None,
            "status": self.status,
            "created_at": _format_iso(self.created_at),
        }
        if include_details:
            data["assignments"] = [a.to_dict() for a in self.assignments]
            data["history"] = [h.to_dict() for h in self.history]
        return data

    def to_tracking_dict(self) -> dict[str, object]:
        """Minimal public tracking payload returned after email verification."""
        return {
            "complaint_id": self.complaint_id,
            "title": self.title,
            "category": self.category,
            "priority": self.priority,
            "department_name": self.department.department_name if self.department else None,
            "status": self.status,
            "created_at": _format_iso(self.created_at),
            "history": [h.to_public_dict() for h in self.history],
        }

    def __repr__(self) -> str:
        return f"<Complaint {self.complaint_id}: {self.category}/{self.priority} ({self.status})>"
