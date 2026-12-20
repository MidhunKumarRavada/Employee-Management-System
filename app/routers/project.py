
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from typing import Literal

from app.database import get_db
from app.models.project import Project, ProjectAssignment
from app.models.employee import Employee
from app.models.user import User
from app.models.audit_log import AuditLog

from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectStatusUpdate,
    ProjectAssignmentCreate,
    ProjectAssignmentResponse
)

from app.core.dependencies import get_current_user, require_roles


router = APIRouter(
    prefix="/projects",
    tags=["Project Management"]
)


# Helper: Create audit log
def add_project_audit(
    db: Session,
    user_id: int,
    action: str,
    resource_type: str,
    resource_id: int | None,
    description: str
):
    audit = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        description=description
    )

    db.add(audit)


# Helper: Validate employee
def validate_employee(employee_id: int | None, db: Session):
    if employee_id is None:
        return

    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.is_active == True
    ).first()

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Active employee not found"
        )


# Helper: Validate project
def get_project_or_404(project_id: int, db: Session):
    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project


# Helper: Check employee project access
def check_project_access(
    project: Project,
    current_user: User,
    db: Session
):
    if current_user.role in ["admin", "hr"]:
        return

    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    assignment = db.query(ProjectAssignment).filter(
        ProjectAssignment.project_id == project.id,
        ProjectAssignment.employee_id == current_user.employee_id
    ).first()

    if (
        assignment is None
        and project.manager_id != current_user.employee_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this project"
        )


# 1. Create project
@router.post(
    "/",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED
)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    validate_employee(project_data.manager_id, db)

    project = Project(**project_data.model_dump())

    try:
        db.add(project)
        db.flush()

        add_project_audit(
            db=db,
            user_id=current_user.id,
            action="CREATE",
            resource_type="project",
            resource_id=project.id,
            description=f"Project '{project.name}' created"
        )

        db.commit()
        db.refresh(project)

        return project

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create project"
        )


# 2. Get all projects
@router.get("/", response_model=list[ProjectResponse])
def get_all_projects(
    project_status: Literal[
        "planned", "active", "on_hold", "completed", "cancelled"
    ] | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Project)

    if current_user.role == "employee":
        if current_user.employee_id is None:
            return []

        query = query.filter(
            (Project.manager_id == current_user.employee_id)
            | (
                Project.id.in_(
                    db.query(ProjectAssignment.project_id).filter(
                        ProjectAssignment.employee_id == current_user.employee_id
                    )
                )
            )
        )

    if project_status:
        query = query.filter(Project.status == project_status)

    return (
        query.order_by(Project.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# 3. Get project by ID
@router.get("/{project_id}", response_model=ProjectResponse)
def get_project_by_id(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = get_project_or_404(project_id, db)

    check_project_access(project, current_user, db)

    return project


# 4. Update project details
@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    project = get_project_or_404(project_id, db)

    updates = project_data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    new_start = updates.get("start_date", project.start_date)
    new_end = updates.get("end_date", project.end_date)

    if new_end is not None and new_end < new_start:
        raise HTTPException(
            status_code=422,
            detail="End date cannot be before start date"
        )

    if "manager_id" in updates:
        validate_employee(updates["manager_id"], db)

    updated_fields = ", ".join(updates.keys())

    try:
        for field, value in updates.items():
            setattr(project, field, value)

        add_project_audit(
            db=db,
            user_id=current_user.id,
            action="UPDATE",
            resource_type="project",
            resource_id=project.id,
            description=(
                f"Project '{project.name}' updated. "
                f"Fields: {updated_fields}"
            )
        )

        db.commit()
        db.refresh(project)

        return project

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update project"
        )


# 5. Delete project (Admin only)
@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin"))
):
    project = get_project_or_404(project_id, db)

    project_name = project.name
    project_id_value = project.id

    try:
        add_project_audit(
            db=db,
            user_id=current_user.id,
            action="DELETE",
            resource_type="project",
            resource_id=project_id_value,
            description=f"Project '{project_name}' deleted"
        )

        db.delete(project)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not delete project"
        )


# 6. Update project status
@router.patch(
    "/{project_id}/status",
    response_model=ProjectResponse
)
def update_project_status(
    project_id: int,
    status_data: ProjectStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    project = get_project_or_404(project_id, db)

    old_status = project.status
    new_status = status_data.status

    if old_status == new_status:
        return project

    try:
        project.status = new_status

        add_project_audit(
            db=db,
            user_id=current_user.id,
            action="STATUS_UPDATE",
            resource_type="project",
            resource_id=project.id,
            description=(
                f"Project '{project.name}' status changed "
                f"from '{old_status}' to '{new_status}'"
            )
        )

        db.commit()
        db.refresh(project)

        return project

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update project status"
        )


# 7. Assign employee to project
@router.post(
    "/{project_id}/assignments",
    response_model=ProjectAssignmentResponse,
    status_code=status.HTTP_201_CREATED
)
def assign_employee(
    project_id: int,
    assignment_data: ProjectAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    get_project_or_404(project_id, db)
    validate_employee(assignment_data.employee_id, db)

    existing_assignment = db.query(ProjectAssignment).filter(
        ProjectAssignment.project_id == project_id,
        ProjectAssignment.employee_id == assignment_data.employee_id
    ).first()

    if existing_assignment:
        raise HTTPException(
            status_code=409,
            detail="Employee is already assigned to this project"
        )

    assignment = ProjectAssignment(
        project_id=project_id,
        employee_id=assignment_data.employee_id,
        role=assignment_data.role
    )

    try:
        db.add(assignment)
        db.flush()

        add_project_audit(
            db=db,
            user_id=current_user.id,
            action="ASSIGN",
            resource_type="project_assignment",
            resource_id=assignment.id,
            description=(
                f"Employee {assignment_data.employee_id} assigned "
                f"to project {project_id} with role '{assignment.role}'"
            )
        )

        db.commit()
        db.refresh(assignment)

        return assignment

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Employee assignment already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not assign employee"
        )


# 8. View project assignments
@router.get(
    "/{project_id}/assignments",
    response_model=list[ProjectAssignmentResponse]
)
def get_project_assignments(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = get_project_or_404(project_id, db)

    check_project_access(project, current_user, db)

    return db.query(ProjectAssignment).filter(
        ProjectAssignment.project_id == project_id
    ).all()


# 9. Remove employee from project
@router.delete(
    "/{project_id}/assignments/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def remove_employee(
    project_id: int,
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    project = get_project_or_404(project_id, db)

    assignment = db.query(ProjectAssignment).filter(
        ProjectAssignment.project_id == project_id,
        ProjectAssignment.employee_id == employee_id
    ).first()

    if assignment is None:
        raise HTTPException(
            status_code=404,
            detail="Project assignment not found"
        )

    assignment_id = assignment.id
    project_name = project.name

    try:
        add_project_audit(
            db=db,
            user_id=current_user.id,
            action="REMOVE_ASSIGNMENT",
            resource_type="project_assignment",
            resource_id=assignment_id,
            description=(
                f"Employee {employee_id} removed from "
                f"project '{project_name}'"
            )
        )

        db.delete(assignment)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not remove employee from project"
        )
