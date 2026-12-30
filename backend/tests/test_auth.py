"""Tests for Admin/Staff JWT authentication and strict role-based authorization."""

from __future__ import annotations

from conftest import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    IT_STAFF_EMAIL,
    IT_STAFF_PASSWORD,
)


def test_admin_login_success(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["role"] == "Admin"
    assert data["token_type"] == "Bearer"
    assert data["access_token"]
    assert "password_hash" not in data["user"]


def test_staff_login_success(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": IT_STAFF_EMAIL, "password": IT_STAFF_PASSWORD},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["role"] == "Staff"
    assert data["user"]["department_name"] == "IT Support"
    assert "password_hash" not in data["user"]


def test_login_invalid_credentials(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": ADMIN_EMAIL, "password": "WrongPassword!"},
    )
    assert resp.status_code == 401

    resp_missing = client.post("/api/auth/login", json={"email": ADMIN_EMAIL})
    assert resp_missing.status_code == 400


def test_unauthorized_access_blocked(client):
    assert client.get("/api/admin/complaints").status_code == 401
    assert client.get("/api/admin/analytics").status_code == 401
    assert client.get("/api/staff/complaints").status_code == 401
    assert (
        client.put(
            "/api/staff/complaints/CMP-123/status",
            json={"status": "In Progress"},
        ).status_code
        == 401
    )

    bad_headers = {"Authorization": "Bearer invalid.jwt.token"}
    assert client.get("/api/admin/complaints", headers=bad_headers).status_code == 401


def test_cross_role_access_forbidden(client, admin_headers, it_staff_headers):
    assert client.get("/api/admin/complaints", headers=it_staff_headers).status_code == 403
    assert client.get("/api/admin/analytics", headers=it_staff_headers).status_code == 403
    assert client.get("/api/staff/complaints", headers=admin_headers).status_code == 403
