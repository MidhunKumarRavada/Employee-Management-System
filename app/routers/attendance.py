import calendar
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.database import get_db
from app.models.attendance import Attendance
from app.models.audit_log import AuditLog
from app.models.attendance_verification import AttendanceMonthlyVerification
from app.models.employee import Employee
from app.models.user import User
from app.schemas.attendance import (
    AttendanceCorrectionRequest,
    AttendanceDayReview,
    AttendanceMonthlyVerificationCreate,
    AttendanceMonthlyVerificationResponse,
    AttendanceReportResponse,
    AttendanceResponse,
    EmployeeMonthlyAttendanceReview,
)


router = APIRouter(
    prefix="/attendance",
    tags=["Attendance Management"]
)



# ---------------- AUDIT HELPER ----------------

def add_attendance_audit(
    db: Session,
    user_id: int,
    action: str,
    resource_type: str,
    resource_id: int | None,
    description: str
):
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            description=description
        )
    )


def ensure_attendance_month_not_verified(
    db: Session,
    employee_id: int,
    attendance_date: date
):
    verification = db.query(
        AttendanceMonthlyVerification
    ).filter(
        AttendanceMonthlyVerification.employee_id == employee_id,
        AttendanceMonthlyVerification.period_month == attendance_date.month,
        AttendanceMonthlyVerification.period_year == attendance_date.year
    ).first()

    if verification:
        raise HTTPException(
            status_code=409,
            detail="Attendance for this month is verified and locked"
        )


# ---------------- CHECK IN ----------------

@router.post(
    "/check-in",
    response_model=AttendanceResponse,
    status_code=status.HTTP_201_CREATED
)
def check_in(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee"))
):
    
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not linked to an employee profile"
        )

    now = datetime.now(timezone.utc)
    today = now.date()

    ensure_attendance_month_not_verified(
        db,
        current_user.employee_id,
        today
    )

    existing_attendance = db.query(Attendance).filter(
        Attendance.employee_id == current_user.employee_id,
        Attendance.attendance_date == today
    ).first()

    if existing_attendance:
        raise HTTPException(
            status_code=409,
            detail="Attendance already exists for today"
        )

    attendance = Attendance(
        employee_id=current_user.employee_id,
        attendance_date=today,
        status="present",
        check_in=now
    )

    try:
        db.add(attendance)
        db.flush()

        add_attendance_audit(
            db=db,
            user_id=current_user.id,
            action="CHECK_IN",
            resource_type="attendance",
            resource_id=attendance.id,
            description=(
                f"Employee {current_user.employee_id} checked in "
                f"for {attendance.attendance_date}"
            )
        )

        db.commit()
        db.refresh(attendance)
        return attendance

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Attendance already exists for today"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to record attendance"
        )


# ---------------- CHECK OUT ----------------

@router.patch(
    "/check-out",
    response_model=AttendanceResponse
)
def check_out(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee"))
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not linked to an employee profile"
        )

    now = datetime.now(timezone.utc)
    today = now.date()

    attendance = db.query(Attendance).filter(
        Attendance.employee_id == current_user.employee_id,
        Attendance.attendance_date == today
    ).first()

    if attendance is None:
        raise HTTPException(
            status_code=404,
            detail="You have not checked in today"
        )

    ensure_attendance_month_not_verified(
        db,
        attendance.employee_id,
        attendance.attendance_date
    )

    if attendance.status != "present":
        raise HTTPException(
            status_code=400,
            detail="Cannot check out an absent attendance record"
        )

    if attendance.check_out is not None:
        raise HTTPException(
            status_code=409,
            detail="You have already checked out today"
        )

    try:
        attendance.check_out = now

        add_attendance_audit(
            db=db,
            user_id=current_user.id,
            action="CHECK_OUT",
            resource_type="attendance",
            resource_id=attendance.id,
            description=(
                f"Employee {current_user.employee_id} checked out "
                f"for {attendance.attendance_date}"
            )
        )

        db.commit()
        db.refresh(attendance)
        return attendance

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to record check-out"
        )


# ---------------- MY ATTENDANCE HISTORY ----------------

@router.get(
    "/me",
    response_model=list[AttendanceResponse]
)
def get_my_attendance(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee"))
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not linked to an employee profile"
        )

    return db.query(Attendance).filter(
        Attendance.employee_id == current_user.employee_id
    ).order_by(
        Attendance.attendance_date.desc()
    ).all()


# ---------------- HR/ADMIN MARK ABSENT ----------------

@router.post(
    "/mark-absent",
    response_model=AttendanceResponse,
    status_code=status.HTTP_201_CREATED
)
def mark_absent(
    employee_id: int = Query(..., gt=0),
    attendance_date: date = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    today = datetime.now(timezone.utc).date()

    if attendance_date > today:
        raise HTTPException(
            status_code=400,
            detail="Cannot mark attendance absent for a future date"
        )

    if attendance_date.weekday() == 6:
        raise HTTPException(
            status_code=400,
            detail="Sunday is a weekly holiday"
        )

    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active == True
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Active employee not found"
        )

    ensure_attendance_month_not_verified(
        db,
        employee_id,
        attendance_date
    )

    existing_attendance = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.attendance_date == attendance_date
    ).first()

    if existing_attendance:
        raise HTTPException(
            status_code=409,
            detail="Attendance record already exists for this employee and date"
        )

    attendance = Attendance(
        employee_id=employee_id,
        attendance_date=attendance_date,
        status="absent",
        check_in=None,
        check_out=None
    )

    try:
        db.add(attendance)
        db.flush()

        add_attendance_audit(
            db=db,
            user_id=current_user.id,
            action="MARK_ABSENT",
            resource_type="attendance",
            resource_id=attendance.id,
            description=(
                f"Admin/HR marked employee {employee_id} absent "
                f"for {attendance_date}"
            )
        )

        db.commit()
        db.refresh(attendance)
        return attendance

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Attendance record already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to mark employee absent"
        )


# ---------------- GET ALL ATTENDANCE ----------------

@router.get(
    "/",
    response_model=list[AttendanceResponse]
)
def get_all_attendance(
    employee_id: int | None = Query(default=None, gt=0),
    attendance_date: date | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    query = db.query(Attendance)

    if employee_id is not None:
        query = query.filter(
            Attendance.employee_id == employee_id
        )

    if attendance_date is not None:
        query = query.filter(
            Attendance.attendance_date == attendance_date
        )

    return query.order_by(
        Attendance.attendance_date.desc()
    ).offset(skip).limit(limit).all()


# ---------------- HR ATTENDANCE REPORT ----------------

@router.get(
    "/report",
    response_model=list[AttendanceReportResponse]
)
def get_attendance_report(
    attendance_date: date = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    results = db.query(
        Employee,
        Attendance
    ).outerjoin(
        Attendance,
        and_(
            Employee.id == Attendance.employee_id,
            Attendance.attendance_date == attendance_date
        )
    ).filter(
        Employee.is_active == True
    ).all()

    report = []

    for employee, attendance in results:

        if attendance is None:
            report_status = "Not Recorded"
            check_in = None
            check_out = None
            working_hours = None

        elif attendance.status == "absent":
            report_status = "Absent"
            check_in = None
            check_out = None
            working_hours = None

        else:
            check_in = attendance.check_in
            check_out = attendance.check_out

            if check_out is None:
                report_status = "Incomplete"
                working_hours = None

            else:
                report_status = "Present"
                duration = check_out - check_in
                working_hours = round(
                    duration.total_seconds() / 3600, 2
                )

        report.append({
            "employee_id": employee.id,
            "employee_name": (
                f"{employee.first_name} {employee.last_name}"
            ),
            "attendance_date": attendance_date,
            "check_in": check_in,
            "check_out": check_out,
            "working_hours": working_hours,
            "status": report_status
        })

    return report



@router.get(
    "/monthly-review",
    response_model=list[EmployeeMonthlyAttendanceReview]
)
def monthly_attendance_review(
    period_month: int,
    period_year: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    today = date.today()

    if not 1 <= period_month <= 12:
        raise HTTPException(
            status_code=400,
            detail="Month must be between 1 and 12"
        )

    if not 2000 <= period_year <= 2100:
        raise HTTPException(
            status_code=400,
            detail="Invalid year"
        )

    if (period_year, period_month) >= (today.year, today.month):
        raise HTTPException(
            status_code=400,
            detail="Monthly review is available only for completed months"
        )

    last_day = calendar.monthrange(
        period_year,
        period_month
    )[1]

    start_date = date(period_year, period_month, 1)
    end_date = date(period_year, period_month, last_day)

    working_dates = [
        date(period_year, period_month, day)
        for day in range(1, last_day + 1)
        if date(period_year, period_month, day).weekday() != 6
    ]

    employees = (
        db.query(Employee)
        .filter(Employee.is_active == True)
        .order_by(Employee.id)
        .all()
    )

    attendance_records = (
        db.query(Attendance)
        .filter(
            Attendance.attendance_date >= start_date,
            Attendance.attendance_date <= end_date
        )
        .all()
    )

    attendance_lookup = {
        (record.employee_id, record.attendance_date): record
        for record in attendance_records
    }

    results = []

    for employee in employees:
        days = []

        present_days = 0
        absent_days = 0
        incomplete_days = 0
        unrecorded_days = 0

        for working_date in working_dates:
            record = attendance_lookup.get(
                (employee.id, working_date)
            )

            if record is None:
                status = "Not Recorded"
                unrecorded_days += 1
                check_in = None
                check_out = None

            elif record.status == "absent":
                status = "Absent"
                absent_days += 1
                check_in = None
                check_out = None

            elif record.check_out is None:
                status = "Incomplete"
                incomplete_days += 1
                check_in = record.check_in
                check_out = None

            else:
                status = "Present"
                present_days += 1
                check_in = record.check_in
                check_out = record.check_out

            days.append(
                AttendanceDayReview(
                    attendance_date=working_date,
                    status=status,
                    check_in=check_in,
                    check_out=check_out
                )
            )

        ready = (
            unrecorded_days == 0
            and incomplete_days == 0
        )

        results.append(
            EmployeeMonthlyAttendanceReview(
                employee_id=employee.id,
                employee_name=(
                    f"{employee.first_name} {employee.last_name}"
                ),
                period_month=period_month,
                period_year=period_year,
                working_days=len(working_dates),
                present_days=present_days,
                absent_days=absent_days,
                incomplete_days=incomplete_days,
                unrecorded_days=unrecorded_days,
                ready_for_verification=ready,
                days=days
            )
        )

    return results



@router.post(
    "/verify-month",
    response_model=AttendanceMonthlyVerificationResponse,
    status_code=201
)
def verify_monthly_attendance(
    verification_data: AttendanceMonthlyVerificationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    today = date.today()

    month = verification_data.period_month
    year = verification_data.period_year
    employee_id = verification_data.employee_id

    # Only completed months can be verified.
    if (year, month) >= (today.year, today.month):
        raise HTTPException(
            status_code=400,
            detail="Only completed months can be verified"
        )

    # Confirm employee exists.
    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    # Prevent duplicate verification.
    existing = db.query(AttendanceMonthlyVerification).filter(
        AttendanceMonthlyVerification.employee_id == employee_id,
        AttendanceMonthlyVerification.period_month == month,
        AttendanceMonthlyVerification.period_year == year
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Attendance for this employee and month is already verified"
        )

    last_day = calendar.monthrange(year, month)[1]

    working_dates = [
        date(year, month, day)
        for day in range(1, last_day + 1)
        if date(year, month, day).weekday() != 6
    ]

    records = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.attendance_date >= date(year, month, 1),
        Attendance.attendance_date <= date(year, month, last_day)
    ).all()

    attendance_lookup = {
        record.attendance_date: record
        for record in records
    }

    missing_dates = []
    incomplete_dates = []

    for working_date in working_dates:
        record = attendance_lookup.get(working_date)

        if record is None:
            missing_dates.append(working_date.isoformat())

        elif record.status == "present" and (
            record.check_in is None or record.check_out is None
        ):
            incomplete_dates.append(working_date.isoformat())

    if missing_dates or incomplete_dates:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Attendance cannot be verified. Resolve all missing and incomplete records first.",
                "missing_dates": missing_dates,
                "incomplete_dates": incomplete_dates
            }
        )

    verification = AttendanceMonthlyVerification(
        employee_id=employee_id,
        period_month=month,
        period_year=year,
        status="verified",
        verified_by=current_user.id,
        notes=verification_data.notes
    )

    db.add(verification)

    try:
        db.flush()

        add_attendance_audit(
            db=db,
            user_id=current_user.id,
            action="VERIFY_MONTH",
            resource_type="attendance_monthly_verification",
            resource_id=verification.id,
            description=(
                f"Attendance verified for employee {employee_id} "
                f"for {year}-{month:02d}"
            )
        )

        db.commit()
        db.refresh(verification)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Attendance for this employee and month has already been verified"
        )

    return verification



@router.post("/correct")
def correct_attendance(
    correction: AttendanceCorrectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    employee_id = correction.employee_id
    attendance_date = correction.attendance_date

    # Do not allow future attendance corrections.
    if attendance_date > date.today():
        raise HTTPException(
            status_code=400,
            detail="Future attendance cannot be corrected"
        )

    # Sunday is a weekly holiday.
    if attendance_date.weekday() == 6:
        raise HTTPException(
            status_code=400,
            detail="Attendance correction is not allowed on Sundays"
        )

    # Check employee.
    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active == True
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Active employee not found"
        )

    # Prevent changes to verified months.
    ensure_attendance_month_not_verified(
        db,
        employee_id,
        attendance_date
    )

    # Find an existing attendance record.
    attendance = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.attendance_date == attendance_date
    ).first()

    if attendance is None:
        # Create a new present record.
        attendance = Attendance(
            employee_id=employee_id,
            attendance_date=attendance_date,
            status="present",
            check_in=correction.check_in,
            check_out=correction.check_out
        )
        db.add(attendance)

    else:
        # Correct an existing absent or present record.
        attendance.status = "present"
        attendance.check_in = correction.check_in
        attendance.check_out = correction.check_out

    try:
        db.flush()

        add_attendance_audit(
            db=db,
            user_id=current_user.id,
            action="CORRECT",
            resource_type="attendance",
            resource_id=attendance.id,
            description=(
                f"Admin/HR corrected attendance for employee {employee_id} "
                f"on {attendance_date}"
            )
        )

        db.commit()
        db.refresh(attendance)

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to correct attendance"
        )

    return {
        "message": "Attendance corrected successfully",
        "attendance_id": attendance.id,
        "employee_id": attendance.employee_id,
        "attendance_date": attendance.attendance_date,
        "status": attendance.status
    }


# ---------------- GET ATTENDANCE BY ID ----------------

@router.get(
    "/{attendance_id}",
    response_model=AttendanceResponse
)
def get_attendance_by_id(
    attendance_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    attendance = db.query(Attendance).filter(
        Attendance.id == attendance_id
    ).first()

    if attendance is None:
        raise HTTPException(
            status_code=404,
            detail="Attendance record not found"
        )

    return attendance
