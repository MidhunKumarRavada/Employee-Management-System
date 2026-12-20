
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db
from app.models.leave import Leave
from app.models.user import User
from app.models.audit_log import AuditLog
from app.schemas.leave import LeaveCreate, LeaveReview, LeaveResponse
from app.core.dependencies import get_current_user, require_roles


router = APIRouter(
    prefix="/leaves",
    tags=["Leave Management"]
)


# ---------------- AUDIT HELPER ----------------

def add_leave_audit(
    db: Session,
    user_id: int,
    action: str,
    leave_id: int,
    description: str
):
    audit_log = AuditLog(
        user_id=user_id,
        action=action,
        resource_type="leave",
        resource_id=leave_id,
        description=description
    )

    db.add(audit_log)


# 1. Apply for leave
@router.post(
    "/",
    response_model=LeaveResponse,
    status_code=status.HTTP_201_CREATED
)
def apply_leave(
    leave_data: LeaveCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee"))
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=400,
            detail="Your account is not linked to an employee record"
        )

    overlapping_leave = db.query(Leave).filter(
        Leave.employee_id == current_user.employee_id,
        Leave.status.in_(["pending", "approved"]),
        Leave.start_date <= leave_data.end_date,
        Leave.end_date >= leave_data.start_date
    ).first()

    if overlapping_leave:
        raise HTTPException(
            status_code=409,
            detail="You already have a pending or approved leave during these dates"
        )

    new_leave = Leave(
        employee_id=current_user.employee_id,
        leave_type=leave_data.leave_type,
        start_date=leave_data.start_date,
        end_date=leave_data.end_date,
        reason=leave_data.reason
    )

    try:
        db.add(new_leave)
        db.flush()

        add_leave_audit(
            db=db,
            user_id=current_user.id,
            action="CREATE",
            leave_id=new_leave.id,
            description=(
                f"Employee {current_user.employee_id} "
                f"applied for {new_leave.leave_type} leave"
            )
        )

        db.commit()
        db.refresh(new_leave)

        return new_leave

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create leave request"
        )


# 2. View own leave requests
@router.get("/me", response_model=list[LeaveResponse])
def get_my_leaves(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee"))
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=400,
            detail="Your account is not linked to an employee record"
        )

    return (
        db.query(Leave)
        .filter(Leave.employee_id == current_user.employee_id)
        .order_by(Leave.created_at.desc())
        .all()
    )


# 3. Cancel a pending leave request
@router.delete("/{leave_id}/cancel")
def cancel_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("employee"))
):
    leave = db.query(Leave).filter(
        Leave.id == leave_id,
        Leave.employee_id == current_user.employee_id
    ).first()

    if leave is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found"
        )

    if leave.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Only pending leave requests can be cancelled"
        )

    try:
        employee_id = leave.employee_id
        leave_type = leave.leave_type

        add_leave_audit(
            db=db,
            user_id=current_user.id,
            action="CANCEL",
            leave_id=leave.id,
            description=(
                f"Employee {employee_id} cancelled "
                f"their pending {leave_type} leave request"
            )
        )

        db.delete(leave)
        db.commit()

        return {"message": "Leave request cancelled successfully"}

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to cancel leave request"
        )


# 4. View all leave requests (Admin / HR)
@router.get("/", response_model=list[LeaveResponse])
def get_all_leaves(
    leave_status: Literal["pending", "approved", "rejected"] | None = Query(
        default=None,
        alias="status"
    ),
    employee_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    query = db.query(Leave)

    if leave_status:
        query = query.filter(Leave.status == leave_status)

    if employee_id:
        query = query.filter(Leave.employee_id == employee_id)

    return (
        query.order_by(Leave.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# 5. Approve or reject a leave request (Admin / HR)
@router.patch("/{leave_id}/review", response_model=LeaveResponse)
def review_leave(
    leave_id: int,
    review_data: LeaveReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    leave = db.query(Leave).filter(Leave.id == leave_id).first()

    if leave is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found"
        )

    if current_user.employee_id == leave.employee_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot review your own leave request"
        )

    if leave.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="This leave request has already been reviewed"
        )

    try:
        leave.status = review_data.status
        leave.reviewed_by = current_user.id
        leave.reviewed_at = datetime.now(timezone.utc)

        if review_data.status == "approved":
            leave.is_paid = review_data.is_paid
        else:
            leave.is_paid = None

        action = (
            "APPROVE"
            if review_data.status == "approved"
            else "REJECT"
        )

        add_leave_audit(
            db=db,
            user_id=current_user.id,
            action=action,
            leave_id=leave.id,
            description=(
                f"Leave request {leave.id} for employee "
                f"{leave.employee_id} was {review_data.status}"
            )
        )

        db.commit()
        db.refresh(leave)

        return leave

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to review leave request"
        )


# 6. View individual leave request (Admin / HR)
@router.get("/{leave_id}", response_model=LeaveResponse)
def get_leave_by_id(
    leave_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    leave = db.query(Leave).filter(Leave.id == leave_id).first()

    if leave is None:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found"
        )

    return leave
