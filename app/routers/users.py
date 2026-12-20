
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import get_db
from app.models.user import User
from app.models.employee import Employee
from app.schemas.user import UserProvision, UserResponse
from app.core.security import hash_password
from app.core.dependencies import require_roles

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/users",
    tags=["User Management"]
)


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_user(
    user_data: UserProvision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "hr"))
):
    # HR can create Employee accounts only.
    if current_user.role == "hr" and user_data.role != "employee":
        raise HTTPException(
            status_code=403,
            detail="HR can create Employee accounts only"
        )

    # Check username and email uniqueness.
    existing_user = db.query(User).filter(
        (User.username == user_data.username) |
        (User.email == user_data.email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists"
        )

    # Validate employee association.
    if user_data.employee_id is not None:
        employee = db.query(Employee).filter(
            Employee.id == user_data.employee_id
        ).first()

        if employee is None:
            raise HTTPException(
                status_code=404,
                detail="Employee not found"
            )

        existing_account = db.query(User).filter(
            User.employee_id == user_data.employee_id
        ).first()

        if existing_account:
            raise HTTPException(
                status_code=409,
                detail="This employee already has a user account"
            )

    user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        role=user_data.role,
        employee_id=user_data.employee_id
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

        logger.info(
            "User created: %s with role %s",
            user.username,
            user.role
        )

        return user

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username, email or employee account already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Database error while creating user")

        raise HTTPException(
            status_code=500,
            detail="Unable to create user"
        )
