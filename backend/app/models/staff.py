"""Staff and Admin account model (no student accounts are stored)."""

from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

ALLOWED_ROLES = ("Admin", "Staff")


class Staff(db.Model):
    __tablename__ = "staff"
    __table_args__ = (
        db.CheckConstraint("role IN ('Admin', 'Staff')", name="ck_staff_role"),
    )

    staff_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.department_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    role = db.Column(db.String(20), nullable=False)

    department = db.relationship("Department", back_populates="staff_members")
    assignments = db.relationship(
        "Assignment",
        back_populates="staff_member",
        lazy="dynamic",
    )
    history_updates = db.relationship(
        "ComplaintHistory",
        back_populates="updated_by_staff",
        lazy="dynamic",
    )

    def set_password(self, raw_password: str) -> None:
        if not raw_password or len(raw_password) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        if not raw_password or not self.password_hash:
            return False
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict[str, object]:
        """Serialize safe staff fields without exposing password_hash."""
        return {
            "staff_id": self.staff_id,
            "name": self.name,
            "email": self.email,
            "department_id": self.department_id,
            "department_name": self.department.department_name if self.department else None,
            "role": self.role,
        }

    def __repr__(self) -> str:
        return f"<Staff {self.staff_id}: {self.email} ({self.role})>"
