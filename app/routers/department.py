
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import get_db
from app.models.department import Department
from app.models.employee import Employee
from app.models.audit_log import AuditLog

from app.schemas.department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentResponse
)

from app.core.dependencies import require_roles

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/departments",
    tags=["Departments"]
)


# ---------------- AUDIT HELPER ----------------

def add_department_audit(
    db: Session,
    user_id: int,
    action: str,
    department_id: int,
    description: str
):
    audit = AuditLog(
        user_id=user_id,
        action=action,
        resource_type="department",
        resource_id=department_id,
        description=description
    )

    db.add(audit)


# ---------------- CREATE DEPARTMENT ----------------

@router.post(
    "/",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_department(
    department_data: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    department = Department(**department_data.model_dump())

    try:
        db.add(department)

        # Generate department ID before creating audit record.
        db.flush()

        add_department_audit(
            db=db,
            user_id=current_user.id,
            action="CREATE",
            department_id=department.id,
            description=f"Department {department.name} created"
        )

        db.commit()
        db.refresh(department)

        logger.info("Department created: %s", department.id)

        return department

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Department already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while creating department")
        raise HTTPException(
            status_code=500,
            detail="Unable to create department"
        )


# ---------------- GET ALL DEPARTMENTS ----------------

@router.get("/", response_model=list[DepartmentResponse])
def get_all_departments(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr", "employee"))
):
    departments = db.query(Department).all()

    logger.info("Fetched %d departments", len(departments))

    return departments


# ---------------- GET DEPARTMENT BY ID ----------------

@router.get("/{department_id}", response_model=DepartmentResponse)
def get_department_by_id(
    department_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr", "employee"))
):
    department = db.query(Department).filter(
        Department.id == department_id
    ).first()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    return department


# ---------------- UPDATE DEPARTMENT (PUT) ----------------

@router.put("/{department_id}", response_model=DepartmentResponse)
def update_department(
    department_id: int,
    department_data: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    department = db.query(Department).filter(
        Department.id == department_id
    ).first()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    try:
        for key, value in department_data.model_dump().items():
            setattr(department, key, value)

        add_department_audit(
            db=db,
            user_id=current_user.id,
            action="UPDATE",
            department_id=department.id,
            description=f"Department {department.name} updated"
        )

        db.commit()
        db.refresh(department)

        logger.info("Department updated: %s", department_id)

        return department

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Department name already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while updating department")
        raise HTTPException(
            status_code=500,
            detail="Unable to update department"
        )


# ---------------- PARTIAL UPDATE DEPARTMENT ----------------

@router.patch("/{department_id}", response_model=DepartmentResponse)
def partial_update_department(
    department_id: int,
    department_data: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    department = db.query(Department).filter(
        Department.id == department_id
    ).first()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    update_data = department_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    try:
        for key, value in update_data.items():
            setattr(department, key, value)

        add_department_audit(
            db=db,
            user_id=current_user.id,
            action="UPDATE",
            department_id=department.id,
            description=(
                f"Department {department.name} partially updated. "
                f"Fields: {', '.join(update_data.keys())}"
            )
        )

        db.commit()
        db.refresh(department)

        logger.info("Department partially updated: %s", department_id)

        return department

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Department name already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while partially updating department")
        raise HTTPException(
            status_code=500,
            detail="Unable to update department"
        )


# ---------------- DELETE DEPARTMENT ----------------

@router.delete(
    "/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin"))
):
    department = db.query(Department).filter(
        Department.id == department_id
    ).first()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )

    assigned_employees = db.query(Employee).filter(
        Employee.department_id == department_id
    ).count()

    if assigned_employees > 0:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete department while employees are assigned to it"
        )

    try:
        department_name = department.name

        add_department_audit(
            db=db,
            user_id=current_user.id,
            action="DELETE",
            department_id=department.id,
            description=f"Department {department_name} deleted"
        )

        db.delete(department)
        db.commit()

        logger.info("Department deleted: %s", department_id)

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while deleting department")
        raise HTTPException(
            status_code=500,
            detail="Unable to delete department"
        )
