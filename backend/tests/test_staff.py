"""Tests for Staff assignment isolation, status transitions, and tracking updates."""

from __future__ import annotations


def test_staff_sees_and_updates_only_assigned_complaints(
    client,
    admin_headers,
    it_staff_headers,
    elec_staff_headers,
    accounts,
    network_complaint_payload,
):
    cid = client.post("/api/complaints", json=network_complaint_payload).get_json()[
        "complaint_id"
    ]

    assign_resp = client.put(
        f"/api/admin/complaints/{cid}/assign",
        headers=admin_headers,
        json={"staff_id": accounts["it_staff_id"]},
    )
    assert assign_resp.status_code == 200

    # IT staff sees the complaint; Electrical staff sees none.
    it_list = client.get("/api/staff/complaints", headers=it_staff_headers)
    elec_list = client.get("/api/staff/complaints", headers=elec_staff_headers)
    assert it_list.status_code == 200
    assert elec_list.status_code == 200
    assert len(it_list.get_json()["items"]) == 1
    assert len(elec_list.get_json()["items"]) == 0

    # Electrical staff cannot modify IT staff's complaint.
    forbidden = client.put(
        f"/api/staff/complaints/{cid}/status",
        headers=elec_staff_headers,
        json={"status": "In Progress", "remarks": "Unauthorized attempt"},
    )
    assert forbidden.status_code == 403

    # Invalid status value rejected.
    bad_status = client.put(
        f"/api/staff/complaints/{cid}/status",
        headers=it_staff_headers,
        json={"status": "Pending", "remarks": "Invalid transition"},
    )
    assert bad_status.status_code == 400

    # Resolving without remarks is rejected.
    missing_remarks = client.put(
        f"/api/staff/complaints/{cid}/status",
        headers=it_staff_headers,
        json={"status": "Resolved"},
    )
    assert missing_remarks.status_code == 400

    # Move Assigned -> In Progress -> Resolved.
    prog = client.put(
        f"/api/staff/complaints/{cid}/status",
        headers=it_staff_headers,
        json={"status": "In Progress", "remarks": "Investigating core switch."},
    )
    assert prog.status_code == 200
    assert prog.get_json()["status"] == "In Progress"

    done = client.put(
        f"/api/staff/complaints/{cid}/status",
        headers=it_staff_headers,
        json={"status": "Resolved", "remarks": "Replaced faulty uplink cable."},
    )
    assert done.status_code == 200
    assert done.get_json()["status"] == "Resolved"
    assert len(done.get_json()["history"]) == 4

    # Reopening Resolved -> In Progress rejected.
    reopen = client.put(
        f"/api/staff/complaints/{cid}/status",
        headers=it_staff_headers,
        json={"status": "In Progress", "remarks": "Trying to reopen."},
    )
    assert reopen.status_code == 400

    # Student tracking reflects full verified lifecycle.
    track = client.get(
        "/api/complaints/track",
        query_string={
            "complaint_id": cid,
            "email": network_complaint_payload["student_email"],
        },
    )
    assert track.status_code == 200
    assert track.get_json()["status"] == "Resolved"
    assert len(track.get_json()["history"]) == 4
