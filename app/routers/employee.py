
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.models.user import User
from app.core.dependencies import get_current_user, require_roles
from app.models.department import Department
from app.database import get_db
from app.models.employee import Employee
from app.models.audit_log import AuditLog
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeResponse
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/employees",
    tags=["Employees"]
)


# ---------------- VALIDATE DEPARTMENT ----------------

def validate_department(department_id: int | None, db: Session):
    if department_id is None:
        return

    department = db.query(Department).filter(
        Department.id == department_id
    ).first()

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found"
        )


# ---------------- AUDIT HELPER ----------------

def add_employee_audit(
    db: Session,
    user_id: int,
    action: str,
    employee_id: int,
    description: str
):
    audit_log = AuditLog(
        user_id=user_id,
        action=action,
        resource_type="employee",
        resource_id=employee_id,
        description=description
    )

    db.add(audit_log)


# ---------------- CREATE EMPLOYEE ----------------

@router.post(
    "/",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED
)
def create_employee(
    employee_data: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    validate_department(employee_data.department_id, db)

    employee = Employee(**employee_data.model_dump())

    try:
        db.add(employee)
        db.flush()

        add_employee_audit(
            db=db,
            user_id=current_user.id,
            action="CREATE",
            employee_id=employee.id,
            description=f"Employee {employee.first_name} {employee.last_name} created"
        )

        db.commit()
        db.refresh(employee)

        logger.info("Employee created: %s", employee.id)
        return employee

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Employee with this email already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while creating employee")
        raise HTTPException(
            status_code=500,
            detail="Unable to create employee"
        )


# ---------------- GET MY PROFILE ----------------

@router.get("/me", response_model=EmployeeResponse)
def get_my_employee_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=404,
            detail="No employee profile linked to this account"
        )

    employee = db.query(Employee).filter(
        Employee.id == current_user.employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee profile not found"
        )

    return employee


# ---------------- GET ALL EMPLOYEES ----------------

@router.get("/", response_model=list[EmployeeResponse])
def get_all_employees(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    employees = (
        db.query(Employee)
        .offset(skip)
        .limit(limit)
        .all()
    )

    logger.info("Fetched %d employees", len(employees))
    return employees


# ---------------- GET EMPLOYEE BY ID ----------------

@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee_by_id(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr", "employee"))
):
    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    return employee


# ---------------- UPDATE EMPLOYEE (PUT) ----------------

@router.put("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: int,
    employee_data: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    validate_department(employee_data.department_id, db)

    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    for key, value in employee_data.model_dump().items():
        setattr(employee, key, value)

    try:
        add_employee_audit(
            db=db,
            user_id=current_user.id,
            action="UPDATE",
            employee_id=employee_id,
            description=f"Employee {employee.first_name} {employee.last_name} details replaced"
        )

        db.commit()
        db.refresh(employee)

        logger.info("Employee replaced: %s", employee_id)
        return employee

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already belongs to another employee"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while updating employee")
        raise HTTPException(
            status_code=500,
            detail="Unable to update employee"
        )


# ---------------- PARTIAL UPDATE (PATCH) ----------------

@router.patch("/{employee_id}", response_model=EmployeeResponse)
def partial_update_employee(
    employee_id: int,
    employee_data: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin", "hr"))
):
    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    update_data = employee_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    if "department_id" in update_data:
        validate_department(update_data["department_id"], db)

    for key, value in update_data.items():
        setattr(employee, key, value)

    try:
        add_employee_audit(
            db=db,
            user_id=current_user.id,
            action="UPDATE",
            employee_id=employee_id,
            description=f"Employee {employee.first_name} {employee.last_name} partially updated"
        )

        db.commit()
        db.refresh(employee)

        logger.info("Employee partially updated: %s", employee_id)
        return employee

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already belongs to another employee"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while updating employee")
        raise HTTPException(
            status_code=500,
            detail="Unable to update employee"
        )


# ---------------- DELETE EMPLOYEE ----------------

@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin"))
):
    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    try:
        employee_name = f"{employee.first_name} {employee.last_name}"

        add_employee_audit(
            db=db,
            user_id=current_user.id,
            action="DELETE",
            employee_id=employee_id,
            description=f"Employee {employee_name} deleted"
        )

        db.delete(employee)
        db.commit()

        logger.info("Employee deleted: %s", employee_id)

        return {
            "message": "Employee deleted successfully"
        }

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while deleting employee")
        raise HTTPException(
            status_code=500,
            detail="Unable to delete employee"
        )


# ---------------- DEACTIVATE EMPLOYEE ----------------



@router.patch(
    "/{employee_id}/status",
    response_model=EmployeeResponse
)
def update_employee_status(
    employee_id: int,
    status_data: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("admin"))
):
    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    new_status = status_data.action == "activate"

    if employee.is_active == new_status:
        raise HTTPException(
            status_code=400,
            detail=f"Employee is already {status_data.action}d"
        )

    try:
        employee.is_active = new_status

        add_employee_audit(
            db=db,
            user_id=current_user.id,
            action=status_data.action.upper(),
            employee_id=employee_id,
            description=(
                f"Employee {employee.first_name} "
                f"{employee.last_name} {status_data.action}d"
            )
        )

        db.commit()
        db.refresh(employee)

        logger.info(
            "Employee %s: %s",
            status_data.action,
            employee_id
        )

        return employee

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error updating employee status")

        raise HTTPException(
            status_code=500,
            detail="Unable to update employee status"
        )
