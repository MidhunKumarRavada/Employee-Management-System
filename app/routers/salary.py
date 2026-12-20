
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import get_db
from app.models.salary import SalaryStructure
from app.models.employee import Employee
from app.models.user import User
from app.models.audit_log import AuditLog

from app.schemas.salary import (
    SalaryStructureCreate,
    SalaryStructureResponse
)

from app.core.dependencies import require_roles


router = APIRouter(
    prefix="/salary",
    tags=["Salary Management"]
)


# ---------------- AUDIT HELPER ----------------

def add_salary_audit(
    db: Session,
    user_id: int,
    action: str,
    resource_id: int,
    description: str
):
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            resource_type="salary_structure",
            resource_id=resource_id,
            description=description
        )
    )


# ---------------- EMPLOYEE VALIDATION ----------------

def validate_employee(employee_id: int, db: Session):
    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active.is_(True)
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Active employee not found"
        )


# ---------------- GET CURRENT SALARY ----------------

def get_salary_or_404(employee_id: int, db: Session):
    today = date.today()

    salary = db.query(SalaryStructure).filter(
        SalaryStructure.employee_id == employee_id,
        SalaryStructure.is_active.is_(True),
        SalaryStructure.effective_from <= today,
        (
            (SalaryStructure.effective_to.is_(None))
            | (SalaryStructure.effective_to >= today)
        )
    ).order_by(
        SalaryStructure.effective_from.desc()
    ).first()

    if salary is None:
        raise HTTPException(
            status_code=404,
            detail="Current salary structure not found"
        )

    return salary


# ---------------- CREATE SALARY STRUCTURE ----------------

@router.post(
    "/",
    response_model=SalaryStructureResponse,
    status_code=status.HTTP_201_CREATED
)
def create_salary_structure(
    salary_data: SalaryStructureCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    validate_employee(salary_data.employee_id, db)

    try:
        # A new salary has no effective_to date.
        # Therefore, it extends indefinitely from effective_from.
        #
        # Find every existing salary record whose end date is
        # on or after the proposed start date, including future
        # salary records.

        overlapping_salaries = (
            db.query(SalaryStructure)
            .filter(
                SalaryStructure.employee_id == salary_data.employee_id,
                (
                    (SalaryStructure.effective_to.is_(None))
                    | (
                        SalaryStructure.effective_to
                        >= salary_data.effective_from
                    )
                )
            )
            .order_by(SalaryStructure.effective_from)
            .with_for_update()
            .all()
        )

        if len(overlapping_salaries) > 1:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Multiple overlapping salary records already exist. "
                    "Resolve the salary history before adding another."
                )
            )

        if len(overlapping_salaries) == 1:
            existing_salary = overlapping_salaries[0]

            # A later or same-day existing salary would overlap
            # with the new open-ended salary.
            if existing_salary.effective_from >= salary_data.effective_from:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "The new salary effective date overlaps an "
                        "existing or future salary record."
                    )
                )

            # Do not silently modify an administratively deactivated
            # salary record.
            if not existing_salary.is_active:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "An inactive salary record overlaps this date. "
                        "Review the salary history before proceeding."
                    )
                )

            # Close the previous salary one day before the new salary.
            existing_salary.effective_to = (
                salary_data.effective_from - timedelta(days=1)
            )

            add_salary_audit(
                db=db,
                user_id=current_user.id,
                action="UPDATE",
                resource_id=existing_salary.id,
                description=(
                    f"Salary structure closed for employee "
                    f"{salary_data.employee_id}. "
                    f"Effective until {existing_salary.effective_to}"
                )
            )

        # Create the new salary structure.
        salary = SalaryStructure(
            **salary_data.model_dump()
        )

        db.add(salary)
        db.flush()

        # Record creation in the same transaction.
        add_salary_audit(
            db=db,
            user_id=current_user.id,
            action="CREATE",
            resource_id=salary.id,
            description=(
                f"New salary structure created for employee "
                f"{salary.employee_id}, effective from "
                f"{salary.effective_from}"
            )
        )

        db.commit()
        db.refresh(salary)

        return salary

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Salary structure conflicts with existing data"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create salary structure"
        )


# ---------------- GET ALL ACTIVE SALARY STRUCTURES ----------------

@router.get("/", response_model=list[SalaryStructureResponse])
def get_all_salary_structures(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    return (
        db.query(SalaryStructure)
        .filter(SalaryStructure.is_active.is_(True))
        .order_by(
            SalaryStructure.employee_id,
            SalaryStructure.effective_from.desc()
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


# ---------------- GET EMPLOYEE SALARY HISTORY ----------------

@router.get(
    "/{employee_id}/history",
    response_model=list[SalaryStructureResponse]
)
def get_salary_history(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    return (
        db.query(SalaryStructure)
        .filter(SalaryStructure.employee_id == employee_id)
        .order_by(SalaryStructure.effective_from.desc())
        .all()
    )


# ---------------- GET CURRENT SALARY BY EMPLOYEE ----------------

@router.get(
    "/{employee_id}",
    response_model=SalaryStructureResponse
)
def get_salary_structure(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    return get_salary_or_404(employee_id, db)


# ---------------- UPDATE SALARY STRUCTURE ----------------

@router.patch(
    "/{employee_id}",
    response_model=SalaryStructureResponse
)
def update_salary_structure(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    raise HTTPException(
        status_code=409,
        detail=(
            "Salary history must be preserved. "
            "Create a new salary structure using POST /salary/ "
            "with the new effective date."
        )
    )


# ---------------- DEACTIVATE CURRENT SALARY ----------------

@router.patch(
    "/{employee_id}/deactivate",
    response_model=SalaryStructureResponse
)
def deactivate_salary_structure(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin"))
):
    salary = get_salary_or_404(employee_id, db)

    try:
        salary.is_active = False
        salary.effective_to = date.today()

        add_salary_audit(
            db=db,
            user_id=current_user.id,
            action="DEACTIVATE",
            resource_id=salary.id,
            description=(
                f"Salary structure deactivated for employee "
                f"{employee_id}"
            )
        )

        db.commit()
        db.refresh(salary)

        return salary

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not deactivate salary structure"
        )
