"""Audit history model tracking complaint status changes and overrides."""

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


class ComplaintHistory(db.Model):
    __tablename__ = "complaint_history"

    history_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    complaint_id = db.Column(
        db.String(32),
        db.ForeignKey("complaints.complaint_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    updated_by = db.Column(
        db.Integer,
        db.ForeignKey("staff.staff_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    old_status = db.Column(db.String(30), nullable=True)
    new_status = db.Column(db.String(30), nullable=False)
    remarks = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    complaint = db.relationship("Complaint", back_populates="history")
    updated_by_staff = db.relationship("Staff", back_populates="history_updates")

    def to_dict(self) -> dict[str, object]:
        return {
            "history_id": self.history_id,
            "complaint_id": self.complaint_id,
            "updated_by": self.updated_by,
            "updated_by_name": (
                self.updated_by_staff.name if self.updated_by_staff else "System"
            ),
            "old_status": self.old_status,
            "new_status": self.new_status,
            "remarks": self.remarks,
            "updated_at": _format_iso(self.updated_at),
        }

    def to_public_dict(self) -> dict[str, object]:
        """Public history entry without exposing internal staff identifiers."""
        return {
            "old_status": self.old_status,
            "new_status": self.new_status,
            "remarks": self.remarks,
            "updated_at": _format_iso(self.updated_at),
        }

    def __repr__(self) -> str:
        return (
            f"<ComplaintHistory {self.history_id}: {self.complaint_id} "
            f"{self.old_status} -> {self.new_status}>"
        )
