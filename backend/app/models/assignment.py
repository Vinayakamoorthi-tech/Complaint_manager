"""Assignment model linking complaints to responsible department staff."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _format_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


class Assignment(db.Model):
    __tablename__ = "assignments"
    __table_args__ = (
        db.UniqueConstraint(
            "complaint_id", "staff_id", name="uq_assignment_complaint_staff"
        ),
    )

    assignment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    complaint_id = db.Column(
        db.String(32),
        db.ForeignKey("complaints.complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    staff_id = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    complaint = db.relationship("Complaint", back_populates="assignments")
    staff_member = db.relationship("Staff", back_populates="assignments")

    def to_dict(self) -> dict[str, object]:
        return {
            "assignment_id": self.assignment_id,
            "complaint_id": self.complaint_id,
            "staff_id": self.staff_id,
            "staff_name": self.staff_member.name if self.staff_member else None,
            "assigned_at": _format_iso(self.assigned_at),
        }

    def __repr__(self) -> str:
        return f"<Assignment {self.assignment_id}: {self.complaint_id} -> staff {self.staff_id}>"
