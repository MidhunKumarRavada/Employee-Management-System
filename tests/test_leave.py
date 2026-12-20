
from datetime import date, timedelta

from app.models.leave import Leave
from app.models.audit_log import AuditLog


def future_leave_dates():
    start = date.today() + timedelta(days=2)
    end = start + timedelta(days=2)
    return start, end


def leave_payload():
    start, end = future_leave_dates()

    return {
        "leave_type": "casual",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "reason": "Personal family work"
    }


def test_employee_can_apply_for_leave(
    client, linked_employee
):
    response = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    assert response.status_code == 201

    data = response.json()

    assert data["employee_id"] == linked_employee["employee"].id
    assert data["leave_type"] == "casual"
    assert data["status"] == "pending"


def test_leave_application_creates_audit_log(
    client, linked_employee, db_session
):
    response = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    assert response.status_code == 201

    leave_id = response.json()["id"]

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "CREATE",
        AuditLog.resource_type == "leave",
        AuditLog.resource_id == leave_id
    ).first()

    assert audit is not None
    assert audit.user_id == linked_employee["user"].id


def test_employee_cannot_apply_for_leave_without_linked_profile(
    client, employee_headers
):
    response = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=employee_headers
    )

    assert response.status_code == 400


def test_leave_application_rejects_past_dates(
    client, linked_employee
):
    yesterday = date.today() - timedelta(days=1)

    response = client.post(
        "/leaves/",
        json={
            "leave_type": "casual",
            "start_date": yesterday.isoformat(),
            "end_date": yesterday.isoformat(),
            "reason": "Personal family work"
        },
        headers=linked_employee["headers"]
    )

    assert response.status_code == 422


def test_leave_application_rejects_invalid_date_range(
    client, linked_employee
):
    start, end = future_leave_dates()

    response = client.post(
        "/leaves/",
        json={
            "leave_type": "casual",
            "start_date": end.isoformat(),
            "end_date": start.isoformat(),
            "reason": "Personal family work"
        },
        headers=linked_employee["headers"]
    )

    assert response.status_code == 422


def test_leave_application_rejects_invalid_leave_type(
    client, linked_employee
):
    payload = leave_payload()
    payload["leave_type"] = "unpaid"

    response = client.post(
        "/leaves/",
        json=payload,
        headers=linked_employee["headers"]
    )

    assert response.status_code == 422


def test_employee_can_view_own_leave_requests(
    client, linked_employee
):
    create_response = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    assert create_response.status_code == 201

    response = client.get(
        "/leaves/me",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert (
        response.json()[0]["employee_id"]
        == linked_employee["employee"].id
    )


def test_employee_cannot_view_all_leave_requests(
    client, employee_headers
):
    response = client.get(
        "/leaves/",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_overlapping_pending_leave_is_rejected(
    client, linked_employee
):
    first = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    second = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_employee_can_cancel_pending_leave(
    client, linked_employee, db_session
):
    create_response = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    assert create_response.status_code == 201

    leave_id = create_response.json()["id"]

    response = client.delete(
        f"/leaves/{leave_id}/cancel",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 200
    assert response.json()["message"] == (
        "Leave request cancelled successfully"
    )

    assert db_session.query(Leave).filter(
        Leave.id == leave_id
    ).first() is None

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "CANCEL",
        AuditLog.resource_id == leave_id
    ).first()

    assert audit is not None


def test_employee_cannot_cancel_another_employees_leave(
    client, linked_employee, user_factory, auth_headers
):
    create_response = client.post(
        "/leaves/",
        json=leave_payload(),
        headers=linked_employee["headers"]
    )

    leave_id = create_response.json()["id"]

    another_employee = user_factory(
        "employee", "another_leave_employee"
    )

    response = client.delete(
        f"/leaves/{leave_id}/cancel",
        headers=auth_headers(another_employee)
    )

    assert response.status_code == 404



def create_leave_request(client, linked_employee, start_offset=2):
    start = date.today() + timedelta(days=start_offset)
    end = start + timedelta(days=1)

    response = client.post(
        "/leaves/",
        json={
            "leave_type": "casual",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "reason": "Personal family work"
        },
        headers=linked_employee["headers"]
    )

    assert response.status_code == 201
    return response.json()["id"]


def test_hr_can_approve_paid_leave(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "approved",
            "is_paid": True
        },
        headers=hr_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["is_paid"] is True


def test_hr_can_approve_unpaid_leave(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "approved",
            "is_paid": False
        },
        headers=hr_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["is_paid"] is False


def test_hr_can_reject_leave(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "rejected"
        },
        headers=hr_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["is_paid"] is None
    assert response.json()["reviewed_by"] is not None
    assert response.json()["reviewed_at"] is not None


def test_approved_leave_requires_paid_decision(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={"status": "approved"},
        headers=hr_headers
    )

    assert response.status_code == 422


def test_employee_cannot_review_leave(
    client, linked_employee
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "approved",
            "is_paid": True
        },
        headers=linked_employee["headers"]
    )

    assert response.status_code == 403


def test_hr_cannot_review_own_leave(
    client, linked_employee, db_session, auth_headers
):
    leave_id = create_leave_request(client, linked_employee)

    # Convert the existing linked employee account into HR.
    hr_user = linked_employee["user"]
    hr_user.role = "hr"
    db_session.flush()

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "approved",
            "is_paid": True
        },
        headers=auth_headers(hr_user)
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You cannot review your own leave request"
    )


def test_already_reviewed_leave_cannot_be_reviewed_again(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    first_response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "approved",
            "is_paid": True
        },
        headers=hr_headers
    )

    assert first_response.status_code == 200

    second_response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "rejected"
        },
        headers=hr_headers
    )

    assert second_response.status_code == 409


def test_review_nonexistent_leave_returns_404(
    client, hr_headers
):
    response = client.patch(
        "/leaves/999999/review",
        json={
            "status": "approved",
            "is_paid": True
        },
        headers=hr_headers
    )

    assert response.status_code == 404


def test_leave_review_creates_approval_audit(
    client, linked_employee, hr_headers, db_session
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={
            "status": "approved",
            "is_paid": True
        },
        headers=hr_headers
    )

    assert response.status_code == 200

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "APPROVE",
        AuditLog.resource_type == "leave",
        AuditLog.resource_id == leave_id
    ).first()

    assert audit is not None


def test_leave_review_creates_rejection_audit(
    client, linked_employee, hr_headers, db_session
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.patch(
        f"/leaves/{leave_id}/review",
        json={"status": "rejected"},
        headers=hr_headers
    )

    assert response.status_code == 200

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "REJECT",
        AuditLog.resource_id == leave_id
    ).first()

    assert audit is not None


def test_hr_can_view_leave_by_id(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.get(
        f"/leaves/{leave_id}",
        headers=hr_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == leave_id


def test_employee_cannot_view_leave_by_id(
    client, linked_employee
):
    leave_id = create_leave_request(client, linked_employee)

    response = client.get(
        f"/leaves/{leave_id}",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 403


def test_hr_can_filter_leaves_by_status(
    client, linked_employee, hr_headers
):
    leave_id = create_leave_request(client, linked_employee)

    review_response = client.patch(
        f"/leaves/{leave_id}/review",
        json={"status": "rejected"},
        headers=hr_headers
    )

    assert review_response.status_code == 200

    response = client.get(
        "/leaves/?status=rejected",
        headers=hr_headers
    )

    assert response.status_code == 200
    assert all(item["status"] == "rejected" for item in response.json())


def test_admin_can_view_all_leaves(
    client, linked_employee, admin_headers
):
    create_leave_request(client, linked_employee)

    response = client.get(
        "/leaves/",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert len(response.json()) >= 1
