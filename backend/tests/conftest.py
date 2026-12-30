"""Pytest fixtures using an isolated test database (never touches production)."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
for path in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app import create_app, seed_departments  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.department import Department  # noqa: E402
from app.models.staff import Staff  # noqa: E402

ADMIN_EMAIL = "admin@campus.test"
ADMIN_PASSWORD = "AdminStrongPassword!1"
IT_STAFF_EMAIL = "it.staff@campus.test"
IT_STAFF_PASSWORD = "StaffStrongPassword!1"
ELEC_STAFF_EMAIL = "elec.staff@campus.test"
ELEC_STAFF_PASSWORD = "StaffStrongPassword!2"


@pytest.fixture()
def app(tmp_path: Path):
    """Create a fresh Flask app backed by an isolated test database."""
    test_app = create_app(
        config_name="testing",
        config_overrides={
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "ML_MODELS_DIR": str(PROJECT_ROOT / "ml" / "models"),
        },
    )
    with test_app.app_context():
        db.create_all()
        seed_departments()

        it_dept = Department.query.filter_by(department_name="IT Support").first()
        elec_dept = Department.query.filter_by(
            department_name="Electrical Maintenance"
        ).first()

        admin = Staff(
            name="Campus Admin",
            email=ADMIN_EMAIL,
            role="Admin",
            department_id=None,
        )
        admin.set_password(ADMIN_PASSWORD)

        it_staff = Staff(
            name="IT Support Tech",
            email=IT_STAFF_EMAIL,
            role="Staff",
            department_id=it_dept.department_id,
        )
        it_staff.set_password(IT_STAFF_PASSWORD)

        elec_staff = Staff(
            name="Electrical Tech",
            email=ELEC_STAFF_EMAIL,
            role="Staff",
            department_id=elec_dept.department_id,
        )
        elec_staff.set_password(ELEC_STAFF_PASSWORD)

        db.session.add_all([admin, it_staff, elec_staff])
        db.session.commit()

        yield test_app

        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def accounts(app):
    with app.app_context():
        admin = Staff.query.filter_by(email=ADMIN_EMAIL).first()
        it_staff = Staff.query.filter_by(email=IT_STAFF_EMAIL).first()
        elec_staff = Staff.query.filter_by(email=ELEC_STAFF_EMAIL).first()
        return {
            "admin_id": admin.staff_id,
            "it_staff_id": it_staff.staff_id,
            "elec_staff_id": elec_staff.staff_id,
        }


def _login(client, email: str, password: str) -> str:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()["access_token"]


@pytest.fixture()
def admin_headers(client):
    token = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def it_staff_headers(client):
    token = _login(client, IT_STAFF_EMAIL, IT_STAFF_PASSWORD)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def elec_staff_headers(client):
    token = _login(client, ELEC_STAFF_EMAIL, ELEC_STAFF_PASSWORD)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def make_png_bytes():
    def _factory() -> io.BytesIO:
        buf = io.BytesIO()
        Image.new("RGB", (32, 32), color=(40, 120, 200)).save(buf, format="PNG")
        buf.seek(0)
        return buf

    return _factory


@pytest.fixture()
def network_complaint_payload():
    return {
        "student_name": "Asha Kumar",
        "student_email": "asha.kumar@college.edu",
        "student_department": "Computer Science",
        "title": "Lab Internet Down",
        "description": "The entire computer lab has lost internet connectivity during today's practical examination.",
        "location": "CS Lab 2",
    }
