"""Department model representing maintenance/support teams."""

from __future__ import annotations

from app.extensions import db


class Department(db.Model):
    __tablename__ = "departments"

    department_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    department_name = db.Column(db.String(100), nullable=False, unique=True, index=True)

    complaints = db.relationship(
        "Complaint",
        back_populates="department",
        lazy="dynamic",
    )
    staff_members = db.relationship(
        "Staff",
        back_populates="department",
        lazy="dynamic",
    )

    def to_dict(self) -> dict[str, object]:
        return {
            "department_id": self.department_id,
            "department_name": self.department_name,
        }

    def __repr__(self) -> str:
        return f"<Department {self.department_id}: {self.department_name}>"
