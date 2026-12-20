
from datetime import datetime, timezone

from app.models.attendance import Attendance
from app.models.audit_log import AuditLog
import calendar
from datetime import datetime, timezone

from app.models.attendance import Attendance
from app.models.audit_log import AuditLog
from app.models.attendance_verification import AttendanceMonthlyVerification

def test_employee_check_in_success(client, linked_employee, db_session):
    response = client.post(
        "/attendance/check-in",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 201
    data = response.json()

    assert data["employee_id"] == linked_employee["employee"].id
    assert data["status"] == "Incomplete"
    assert data["check_in"] is not None
    assert data["check_out"] is None

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "CHECK_IN",
        AuditLog.resource_id == data["id"]
    ).first()

    assert audit is not None
    assert audit.user_id == linked_employee["user"].id


def test_employee_cannot_check_in_twice(client, linked_employee):
    first_response = client.post(
        "/attendance/check-in",
        headers=linked_employee["headers"]
    )

    second_response = client.post(
        "/attendance/check-in",
        headers=linked_employee["headers"]
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_employee_check_out_success(client, linked_employee, db_session):
    check_in_response = client.post(
        "/attendance/check-in",
        headers=linked_employee["headers"]
    )

    assert check_in_response.status_code == 201

    response = client.patch(
        "/attendance/check-out",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "Present"
    assert data["check_in"] is not None
    assert data["check_out"] is not None
    assert data["working_hours"] is not None
    assert data["working_hours"] >= 0

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "CHECK_OUT",
        AuditLog.resource_id == data["id"]
    ).first()

    assert audit is not None
    assert audit.user_id == linked_employee["user"].id


def test_employee_cannot_check_out_twice(client, linked_employee):
    client.post(
        "/attendance/check-in",
        headers=linked_employee["headers"]
    )

    first_checkout = client.patch(
        "/attendance/check-out",
        headers=linked_employee["headers"]
    )

    second_checkout = client.patch(
        "/attendance/check-out",
        headers=linked_employee["headers"]
    )

    assert first_checkout.status_code == 200
    assert second_checkout.status_code == 409


def test_checkout_without_checkin_returns_404(client, linked_employee):
    response = client.patch(
        "/attendance/check-out",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 404


def test_employee_without_linked_profile_cannot_check_in(
    client,
    employee_headers
):
    response = client.post(
        "/attendance/check-in",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_employee_without_linked_profile_cannot_check_out(
    client,
    employee_headers
):
    response = client.patch(
        "/attendance/check-out",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_employee_can_view_own_attendance(client, linked_employee):
    check_in_response = client.post(
        "/attendance/check-in",
        headers=linked_employee["headers"]
    )

    assert check_in_response.status_code == 201

    response = client.get(
        "/attendance/me",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert (
        response.json()[0]["employee_id"]
        == linked_employee["employee"].id
    )


def test_attendance_me_requires_employee_role(client, admin_headers):
    response = client.get(
        "/attendance/me",
        headers=admin_headers
    )

    assert response.status_code == 403



from datetime import date, timedelta

from app.models.attendance import Attendance
from app.models.audit_log import AuditLog


def previous_working_day():
    day = date.today() - timedelta(days=1)

    while day.weekday() == 6:
        day -= timedelta(days=1)

    return day


def test_hr_can_mark_employee_absent(
    client, hr_headers, existing_employee, db_session
):
    attendance_date = previous_working_day()

    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 201
    data = response.json()

    assert data["employee_id"] == existing_employee.id
    assert data["status"] == "Absent"
    assert data["check_in"] is None
    assert data["check_out"] is None

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "MARK_ABSENT",
        AuditLog.resource_id == data["id"]
    ).first()

    assert audit is not None


def test_employee_cannot_mark_absent(
    client, employee_headers, existing_employee
):
    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": previous_working_day().isoformat()
        },
        headers=employee_headers
    )

    assert response.status_code == 403


def test_cannot_mark_absent_for_future_date(
    client, hr_headers, existing_employee
):
    future_date = date.today() + timedelta(days=1)

    while future_date.weekday() == 6:
        future_date += timedelta(days=1)

    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": future_date.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 400


def test_cannot_mark_absent_on_sunday(
    client, hr_headers, existing_employee
):
    sunday = date.today()

    while sunday.weekday() != 6:
        sunday -= timedelta(days=1)

    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": sunday.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 400


def test_mark_absent_for_nonexistent_employee(
    client, hr_headers
):
    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": 999999,
            "attendance_date": previous_working_day().isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 404


def test_cannot_mark_absent_twice(
    client, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    first_response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    second_response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_admin_can_list_attendance(
    client, admin_headers, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    response = client.get(
        "/attendance/",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_employee_cannot_list_all_attendance(
    client, employee_headers
):
    response = client.get(
        "/attendance/",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_attendance_list_filters_by_employee(
    client, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    response = client.get(
        "/attendance/",
        params={"employee_id": existing_employee.id},
        headers=hr_headers
    )

    assert response.status_code == 200
    assert all(
        item["employee_id"] == existing_employee.id
        for item in response.json()
    )


def test_attendance_list_pagination(
    client, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    response = client.get(
        "/attendance/",
        params={"skip": 0, "limit": 1},
        headers=hr_headers
    )

    assert response.status_code == 200
    assert len(response.json()) <= 1


def test_get_attendance_by_id(
    client, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    create_response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    attendance_id = create_response.json()["id"]

    response = client.get(
        f"/attendance/{attendance_id}",
        headers=hr_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == attendance_id


def test_get_nonexistent_attendance_by_id(client, hr_headers):
    response = client.get(
        "/attendance/999999",
        headers=hr_headers
    )

    assert response.status_code == 404


def test_hr_can_correct_attendance(
    client, hr_headers, existing_employee, db_session
):
    attendance_date = previous_working_day()

    check_in = datetime.combine(
        attendance_date,
        datetime.min.time()
    ).replace(hour=9, tzinfo=timezone.utc)

    check_out = check_in.replace(hour=17)

    response = client.post(
        "/attendance/correct",
        json={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat(),
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "present"
    assert data["employee_id"] == existing_employee.id

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "CORRECT",
        AuditLog.resource_id == data["attendance_id"]
    ).first()

    assert audit is not None


def test_employee_cannot_correct_attendance(
    client, employee_headers, existing_employee
):
    attendance_date = previous_working_day()

    check_in = datetime.combine(
        attendance_date,
        datetime.min.time()
    ).replace(hour=9, tzinfo=timezone.utc)

    check_out = check_in.replace(hour=17)

    response = client.post(
        "/attendance/correct",
        json={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat(),
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat()
        },
        headers=employee_headers
    )

    assert response.status_code == 403



from datetime import date, timedelta


def previous_month():
    today = date.today()
    if today.month == 1:
        return 12, today.year - 1
    return today.month - 1, today.year


def test_hr_can_view_daily_attendance_report(
    client, hr_headers, existing_employee
):
    attendance_date = date.today() - timedelta(days=1)

    while attendance_date.weekday() == 6:
        attendance_date -= timedelta(days=1)

    create_response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    assert create_response.status_code == 201

    response = client.get(
        "/attendance/report",
        params={"attendance_date": attendance_date.isoformat()},
        headers=hr_headers
    )

    assert response.status_code == 200

    employee_report = next(
        item for item in response.json()
        if item["employee_id"] == existing_employee.id
    )

    assert employee_report["status"] == "Absent"


def test_daily_report_shows_not_recorded(
    client, hr_headers, existing_employee
):
    attendance_date = date.today() - timedelta(days=1)

    while attendance_date.weekday() == 6:
        attendance_date -= timedelta(days=1)

    response = client.get(
        "/attendance/report",
        params={"attendance_date": attendance_date.isoformat()},
        headers=hr_headers
    )

    assert response.status_code == 200

    employee_report = next(
        item for item in response.json()
        if item["employee_id"] == existing_employee.id
    )

    assert employee_report["status"] == "Not Recorded"


def test_employee_cannot_view_daily_report(
    client, employee_headers
):
    response = client.get(
        "/attendance/report",
        params={"attendance_date": date.today().isoformat()},
        headers=employee_headers
    )

    assert response.status_code == 403


def test_monthly_review_returns_employee_summary(
    client, hr_headers, existing_employee
):
    month, year = previous_month()

    response = client.get(
        "/attendance/monthly-review",
        params={
            "period_month": month,
            "period_year": year
        },
        headers=hr_headers
    )

    assert response.status_code == 200

    employee_review = next(
        item for item in response.json()
        if item["employee_id"] == existing_employee.id
    )

    assert employee_review["period_month"] == month
    assert employee_review["period_year"] == year
    assert employee_review["working_days"] > 0
    assert employee_review["unrecorded_days"] > 0
    assert employee_review["ready_for_verification"] is False


def test_monthly_review_rejects_current_month(
    client, hr_headers
):
    today = date.today()

    response = client.get(
        "/attendance/monthly-review",
        params={
            "period_month": today.month,
            "period_year": today.year
        },
        headers=hr_headers
    )

    assert response.status_code == 400


def test_monthly_review_rejects_invalid_month(
    client, hr_headers
):
    response = client.get(
        "/attendance/monthly-review",
        params={
            "period_month": 13,
            "period_year": 2026
        },
        headers=hr_headers
    )

    assert response.status_code == 400


def test_employee_cannot_view_monthly_review(
    client, employee_headers
):
    month, year = previous_month()

    response = client.get(
        "/attendance/monthly-review",
        params={
            "period_month": month,
            "period_year": year
        },
        headers=employee_headers
    )

    assert response.status_code == 403



def populate_complete_month(db_session, employee_id, month, year):
    """Create an absent attendance record for every working day."""
    last_day = calendar.monthrange(year, month)[1]

    for day in range(1, last_day + 1):
        attendance_date = date(year, month, day)

        if attendance_date.weekday() == 6:
            continue

        db_session.add(
            Attendance(
                employee_id=employee_id,
                attendance_date=attendance_date,
                status="absent",
                check_in=None,
                check_out=None
            )
        )

    db_session.flush()


def verification_payload(employee_id, month, year):
    return {
        "employee_id": employee_id,
        "period_month": month,
        "period_year": year,
        "notes": "Monthly attendance reviewed"
    }


def test_hr_can_verify_complete_month(
    client, hr_headers, existing_employee, db_session
):
    month, year = previous_month()

    populate_complete_month(
        db_session, existing_employee.id, month, year
    )

    response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id, month, year
        ),
        headers=hr_headers
    )

    assert response.status_code == 201

    data = response.json()
    assert data["employee_id"] == existing_employee.id
    assert data["period_month"] == month
    assert data["period_year"] == year
    assert data["status"] == "verified"

    verification = db_session.query(
        AttendanceMonthlyVerification
    ).filter(
        AttendanceMonthlyVerification.employee_id == existing_employee.id,
        AttendanceMonthlyVerification.period_month == month,
        AttendanceMonthlyVerification.period_year == year
    ).first()

    assert verification is not None

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "VERIFY_MONTH",
        AuditLog.resource_id == data["id"]
    ).first()

    assert audit is not None


def test_verification_fails_when_attendance_is_missing(
    client, hr_headers, existing_employee
):
    month, year = previous_month()

    response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id, month, year
        ),
        headers=hr_headers
    )

    assert response.status_code == 400
    assert "missing_dates" in response.json()["detail"]
    assert len(response.json()["detail"]["missing_dates"]) > 0


def test_verification_fails_with_incomplete_attendance(
    client, hr_headers, existing_employee, db_session
):
    month, year = previous_month()

    populate_complete_month(
        db_session, existing_employee.id, month, year
    )

    first_working_day = next(
        date(year, month, day)
        for day in range(1, calendar.monthrange(year, month)[1] + 1)
        if date(year, month, day).weekday() != 6
    )

    attendance = db_session.query(Attendance).filter(
        Attendance.employee_id == existing_employee.id,
        Attendance.attendance_date == first_working_day
    ).first()

    attendance.status = "present"
    attendance.check_in = datetime(
        year, month, first_working_day.day,
        9, 0, tzinfo=timezone.utc
    )
    attendance.check_out = None
    db_session.flush()

    response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id, month, year
        ),
        headers=hr_headers
    )

    assert response.status_code == 400
    assert len(response.json()["detail"]["incomplete_dates"]) == 1


def test_cannot_verify_month_twice(
    client, hr_headers, existing_employee, db_session
):
    month, year = previous_month()

    populate_complete_month(
        db_session, existing_employee.id, month, year
    )

    payload = verification_payload(
        existing_employee.id, month, year
    )

    first = client.post(
        "/attendance/verify-month",
        json=payload,
        headers=hr_headers
    )

    second = client.post(
        "/attendance/verify-month",
        json=payload,
        headers=hr_headers
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_cannot_verify_current_month(
    client, hr_headers, existing_employee
):
    today = date.today()

    response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id,
            today.month,
            today.year
        ),
        headers=hr_headers
    )

    assert response.status_code == 400


def test_employee_cannot_verify_month(
    client, employee_headers, existing_employee
):
    month, year = previous_month()

    response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id, month, year
        ),
        headers=employee_headers
    )

    assert response.status_code == 403


def test_verified_month_blocks_absence_marking(
    client, hr_headers, existing_employee, db_session
):
    month, year = previous_month()

    populate_complete_month(
        db_session, existing_employee.id, month, year
    )

    verify_response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id, month, year
        ),
        headers=hr_headers
    )

    assert verify_response.status_code == 201

    locked_date = date(year, month, 1)

    while locked_date.weekday() == 6:
        locked_date += timedelta(days=1)

    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": locked_date.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 409
    assert "verified and locked" in response.json()["detail"]


def test_verified_month_blocks_attendance_correction(
    client, hr_headers, existing_employee, db_session
):
    month, year = previous_month()

    populate_complete_month(
        db_session, existing_employee.id, month, year
    )

    verify_response = client.post(
        "/attendance/verify-month",
        json=verification_payload(
            existing_employee.id, month, year
        ),
        headers=hr_headers
    )

    assert verify_response.status_code == 201

    locked_date = date(year, month, 1)

    while locked_date.weekday() == 6:
        locked_date += timedelta(days=1)

    check_in = datetime(
        year, month, locked_date.day,
        9, 0, tzinfo=timezone.utc
    )
    check_out = datetime(
        year, month, locked_date.day,
        17, 0, tzinfo=timezone.utc
    )

    response = client.post(
        "/attendance/correct",
        json={
            "employee_id": existing_employee.id,
            "attendance_date": locked_date.isoformat(),
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 409
    assert "verified and locked" in response.json()["detail"]



def test_correction_rejects_sunday(
    client, hr_headers, existing_employee
):
    sunday = date.today()

    while sunday.weekday() != 6:
        sunday -= timedelta(days=1)

    check_in = datetime.combine(
        sunday, datetime.min.time()
    ).replace(hour=9, tzinfo=timezone.utc)

    check_out = check_in.replace(hour=17)

    response = client.post(
        "/attendance/correct",
        json={
            "employee_id": existing_employee.id,
            "attendance_date": sunday.isoformat(),
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 400


def test_correction_rejects_future_date(
    client, hr_headers, existing_employee
):
    future_date = date.today() + timedelta(days=1)

    while future_date.weekday() == 6:
        future_date += timedelta(days=1)

    check_in = datetime.combine(
        future_date, datetime.min.time()
    ).replace(hour=9, tzinfo=timezone.utc)

    check_out = check_in.replace(hour=17)

    response = client.post(
        "/attendance/correct",
        json={
            "employee_id": existing_employee.id,
            "attendance_date": future_date.isoformat(),
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 400


def test_cannot_mark_inactive_employee_absent(
    client, hr_headers, existing_employee, db_session
):
    existing_employee.is_active = False
    db_session.flush()

    response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": previous_working_day().isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 404


def test_cannot_verify_nonexistent_employee(
    client, hr_headers
):
    month, year = previous_month()

    response = client.post(
        "/attendance/verify-month",
        json=verification_payload(999999, month, year),
        headers=hr_headers
    )

    assert response.status_code == 404


def test_correction_rejects_checkout_before_checkin(
    client, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    check_in = datetime.combine(
        attendance_date, datetime.min.time()
    ).replace(hour=17, tzinfo=timezone.utc)

    check_out = check_in.replace(hour=9)

    response = client.post(
        "/attendance/correct",
        json={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat(),
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat()
        },
        headers=hr_headers
    )

    assert response.status_code == 422


def test_admin_can_retrieve_attendance_by_id(
    client, admin_headers, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    create_response = client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    attendance_id = create_response.json()["id"]

    response = client.get(
        f"/attendance/{attendance_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == attendance_id


def test_attendance_list_filters_by_date(
    client, hr_headers, existing_employee
):
    attendance_date = previous_working_day()

    client.post(
        "/attendance/mark-absent",
        params={
            "employee_id": existing_employee.id,
            "attendance_date": attendance_date.isoformat()
        },
        headers=hr_headers
    )

    response = client.get(
        "/attendance/",
        params={"attendance_date": attendance_date.isoformat()},
        headers=hr_headers
    )

    assert response.status_code == 200
    assert all(
        item["attendance_date"] == attendance_date.isoformat()
        for item in response.json()
    )
