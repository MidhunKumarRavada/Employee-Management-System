
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import get_db
from app.core.dependencies import require_roles
from app.models.user import User
from app.models.employee import Employee
from app.models.payroll import Payroll
from app.models.audit_log import AuditLog
from app.schemas.payroll import (
    PayrollGenerateRequest,
    PayrollResponse,
)
from app.services.payroll_service import generate_employee_payroll


router = APIRouter(
    prefix="/payroll",
    tags=["Payroll"],
)


# Helper: Create payroll audit log
def add_payroll_audit(
    db: Session,
    user_id: int,
    action: str,
    resource_id: int,
    description: str,
):
    audit = AuditLog(
        user_id=user_id,
        action=action,
        resource_type="payroll",
        resource_id=resource_id,
        description=description,
    )

    db.add(audit)


# 1. Generate payroll
@router.post(
    "/generate",
    response_model=list[PayrollResponse],
    status_code=201,
)
def generate_payroll(
    data: PayrollGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr")),
):
    if data.employee_id is not None:
        employee_ids = [data.employee_id]
    else:
        employees = db.query(Employee).filter(
            Employee.is_active == True
        ).all()

        employee_ids = [employee.id for employee in employees]

    generated_payrolls = []

    try:
        for employee_id in employee_ids:
            payroll = generate_employee_payroll(
                db=db,
                employee_id=employee_id,
                year=data.period_year,
                month=data.period_month,
                commit=False,
            )

            # Generate the payroll ID before creating its audit entry
            db.flush()

            add_payroll_audit(
                db=db,
                user_id=current_user.id,
                action="GENERATE",
                resource_id=payroll.id,
                description=(
                    f"Payroll generated for employee {employee_id} "
                    f"for {data.period_month}/{data.period_year}"
                ),
            )

            generated_payrolls.append(payroll)

        # Payrolls and audit entries commit together
        db.commit()

        for payroll in generated_payrolls:
            db.refresh(payroll)

        return generated_payrolls

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Payroll already exists or a database "
                "constraint was violated"
            ),
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not generate payroll",
        )


# 2. Employee: Get own payroll history
@router.get(
    "/me",
    response_model=list[PayrollResponse],
)
def get_my_payrolls(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee")),
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not linked to an employee record",
        )

    return (
        db.query(Payroll)
        .filter(
            Payroll.employee_id == current_user.employee_id,
            Payroll.status.in_(["approved", "paid"]),
        )
        .order_by(
            Payroll.period_year.desc(),
            Payroll.period_month.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


# 3. Employee: Get own individual payslip
@router.get(
    "/me/{payroll_id}",
    response_model=PayrollResponse,
)
def get_my_payslip(
    payroll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee")),
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not linked to an employee record",
        )

    payroll = db.query(Payroll).filter(
        Payroll.id == payroll_id,
        Payroll.employee_id == current_user.employee_id,
        Payroll.status.in_(["approved", "paid"]),
    ).first()

    if not payroll:
        raise HTTPException(
            status_code=404,
            detail="Payslip not found",
        )

    return payroll


# 4. Admin/HR: Get all payroll records
@router.get("/", response_model=list[PayrollResponse])
def get_all_payrolls(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    employee_id: int | None = Query(default=None, gt=0),
    period_month: int | None = Query(default=None, ge=1, le=12),
    period_year: int | None = Query(default=None, ge=2000),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr")),
):
    query = db.query(Payroll)

    if employee_id is not None:
        query = query.filter(
            Payroll.employee_id == employee_id
        )

    if period_month is not None:
        query = query.filter(
            Payroll.period_month == period_month
        )

    if period_year is not None:
        query = query.filter(
            Payroll.period_year == period_year
        )

    return (
        query
        .order_by(
            Payroll.period_year.desc(),
            Payroll.period_month.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


# 5. Admin/HR: Get payroll by ID
@router.get("/{payroll_id}", response_model=PayrollResponse)
def get_payroll(
    payroll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr")),
):
    payroll = db.query(Payroll).filter(
        Payroll.id == payroll_id
    ).first()

    if not payroll:
        raise HTTPException(
            status_code=404,
            detail="Payroll not found",
        )

    return payroll


# 6. Admin: Approve payroll
@router.patch(
    "/{payroll_id}/approve",
    response_model=PayrollResponse,
)
def approve_payroll(
    payroll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    payroll = db.query(Payroll).filter(
        Payroll.id == payroll_id
    ).with_for_update().first()

    if not payroll:
        raise HTTPException(
            status_code=404,
            detail="Payroll not found",
        )

    if payroll.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Only draft payroll can be approved",
        )

    try:
        payroll.status = "approved"
        payroll.approved_by = current_user.id
        payroll.approved_at = datetime.now(timezone.utc)

        add_payroll_audit(
            db=db,
            user_id=current_user.id,
            action="APPROVE",
            resource_id=payroll.id,
            description=(
                f"Payroll {payroll.id} for employee "
                f"{payroll.employee_id} approved"
            ),
        )

        db.commit()
        db.refresh(payroll)

        return payroll

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not approve payroll",
        )


# 7. Admin: Mark payroll as paid
@router.patch(
    "/{payroll_id}/mark-paid",
    response_model=PayrollResponse,
)
def mark_payroll_paid(
    payroll_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    payroll = db.query(Payroll).filter(
        Payroll.id == payroll_id
    ).with_for_update().first()

    if not payroll:
        raise HTTPException(
            status_code=404,
            detail="Payroll not found",
        )

    if payroll.status != "approved":
        raise HTTPException(
            status_code=409,
            detail="Only approved payroll can be marked as paid",
        )

    try:
        payroll.status = "paid"
        payroll.paid_at = datetime.now(timezone.utc)

        add_payroll_audit(
            db=db,
            user_id=current_user.id,
            action="MARK_PAID",
            resource_id=payroll.id,
            description=(
                f"Payroll {payroll.id} for employee "
                f"{payroll.employee_id} marked as paid"
            ),
        )

        db.commit()
        db.refresh(payroll)

        return payroll

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not mark payroll as paid",
        )
