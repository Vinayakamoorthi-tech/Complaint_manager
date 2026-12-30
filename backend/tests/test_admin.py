"""Tests for Admin complaint listing, review overrides, assignments, and analytics."""

from __future__ import annotations


def test_admin_list_filter_and_pagination(
    client, admin_headers, network_complaint_payload
):
    c1 = client.post("/api/complaints", json=network_complaint_payload).get_json()
    elec_payload = dict(
        network_complaint_payload,
        title="Sparking Switchboard",
        description="Sparks are coming from an electrical switchboard in the classroom.",
    )
    c2 = client.post("/api/complaints", json=elec_payload).get_json()

    all_resp = client.get("/api/admin/complaints?page=1&per_page=1", headers=admin_headers)
    assert all_resp.status_code == 200
    body = all_resp.get_json()
    assert len(body["items"]) == 1
    assert body["pagination"]["total"] == 2
    assert body["pagination"]["pages"] == 2

    filtered = client.get(
        "/api/admin/complaints?category=Network&status=Pending",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    ids = [item["complaint_id"] for item in filtered.get_json()["items"]]
    assert c1["complaint_id"] in ids
    assert c2["complaint_id"] not in ids

    # Invalid filter value rejected
    assert (
        client.get("/api/admin/complaints?category=Bogus", headers=admin_headers).status_code
        == 400
    )


def test_admin_get_complaint_detail_and_404(
    client, admin_headers, network_complaint_payload
):
    cid = client.post("/api/complaints", json=network_complaint_payload).get_json()[
        "complaint_id"
    ]

    detail = client.get(f"/api/admin/complaints/{cid}", headers=admin_headers)
    assert detail.status_code == 200
    body = detail.get_json()
    assert body["complaint_id"] == cid
    assert body["category"] == "Network"
    assert "category_confidence" in body
    assert "priority_confidence" in body
    assert "assignments" in body
    assert len(body["history"]) == 1

    missing = client.get(
        "/api/admin/complaints/CMP-00000000-NOTFOUND", headers=admin_headers
    )
    assert missing.status_code == 404


def test_admin_assign_complaint_validations(
    client, admin_headers, accounts, network_complaint_payload
):
    cid = client.post("/api/complaints", json=network_complaint_payload).get_json()[
        "complaint_id"
    ]

    # Cannot assign to Admin role
    assert (
        client.put(
            f"/api/admin/complaints/{cid}/assign",
            headers=admin_headers,
            json={"staff_id": accounts["admin_id"]},
        ).status_code
        == 400
    )

    # Cannot assign Network complaint to Electrical staff
    assert (
        client.put(
            f"/api/admin/complaints/{cid}/assign",
            headers=admin_headers,
            json={"staff_id": accounts["elec_staff_id"]},
        ).status_code
        == 400
    )

    # Valid assignment to IT Support staff
    ok = client.put(
        f"/api/admin/complaints/{cid}/assign",
        headers=admin_headers,
        json={"staff_id": accounts["it_staff_id"], "remarks": "Please inspect urgently."},
    )
    assert ok.status_code == 200
    assert ok.get_json()["complaint"]["status"] == "Assigned"

    # Duplicate assignment returns 409
    dup = client.put(
        f"/api/admin/complaints/{cid}/assign",
        headers=admin_headers,
        json={"staff_id": accounts["it_staff_id"]},
    )
    assert dup.status_code == 409


def test_admin_override_ai_prediction_and_analytics(
    client, admin_headers, network_complaint_payload
):
    cid = client.post("/api/complaints", json=network_complaint_payload).get_json()[
        "complaint_id"
    ]

    review = client.put(
        f"/api/admin/complaints/{cid}/review",
        headers=admin_headers,
        json={
            "category": "Electrical",
            "priority": "Medium",
            "remarks": "Confirmed UPS electrical fault instead of network.",
        },
    )
    assert review.status_code == 200
    reviewed = review.get_json()
    assert reviewed["category"] == "Electrical"
    assert reviewed["priority"] == "Medium"
    assert reviewed["department_name"] == "Electrical Maintenance"
    assert reviewed["needs_review"] is False
    assert any("Overrides:" in h["remarks"] for h in reviewed["history"])

    analytics = client.get("/api/admin/analytics", headers=admin_headers)
    assert analytics.status_code == 200
    stats = analytics.get_json()
    assert stats["total_complaints"] == 1
    assert stats["pending_complaints"] == 1
    assert stats["resolved_complaints"] == 0
    assert stats["category_statistics"]["Electrical"] == 1
    assert stats["priority_statistics"]["Medium"] == 1
