
import os
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db
from app.core.security import create_access_token

# Import every model so SQLAlchemy registers all tables.
from app.models.employee import Employee
from app.models.department import Department
from app.models.user import User
from app.models.attendance import Attendance
from app.models.leave import Leave
from app.models.project import Project, ProjectAssignment
from app.models.salary import SalaryStructure
from app.models.payroll import Payroll
from app.models.attendance_verification import AttendanceMonthlyVerification
from app.models.audit_log import AuditLog


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:
    raise RuntimeError(
        "TEST_DATABASE_URL environment variable is not configured"
    )

if "employee_test_db" not in TEST_DATABASE_URL:
    raise RuntimeError(
        "Tests must use the employee_test_db database"
    )


engine = create_engine(TEST_DATABASE_URL)

TestingSessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    join_transaction_mode="create_savepoint"
)


@pytest.fixture(scope="session", autouse=True)
def prepare_test_database():
    Base.metadata.create_all(bind=engine)

    yield

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session():
    connection = engine.connect()
    transaction = connection.begin()

    db = TestingSessionLocal(bind=connection)

    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# ---------------- SHARED AUTH FIXTURES ----------------

@pytest.fixture
def user_factory(db_session):
    def create_user(role, username):
        user = User(
            username=username,
            email=f"{username}@example.com",
            password_hash="not_used_in_these_tests",
            role=role,
            is_active=True
        )

        db_session.add(user)
        db_session.flush()

        return user

    return create_user


@pytest.fixture
def auth_headers():
    def generate_headers(user):
        token = create_access_token(
            data={
                "sub": str(user.id),
                "role": user.role
            }
        )

        return {
            "Authorization": f"Bearer {token}"
        }

    return generate_headers


@pytest.fixture
def admin_headers(user_factory, auth_headers):
    user = user_factory("admin", "pytest_admin")
    return auth_headers(user)


@pytest.fixture
def hr_headers(user_factory, auth_headers):
    user = user_factory("hr", "pytest_hr")
    return auth_headers(user)


@pytest.fixture
def employee_headers(user_factory, auth_headers):
    user = user_factory("employee", "pytest_employee")
    return auth_headers(user)


# ---------------- SHARED EMPLOYEE FIXTURE ----------------

@pytest.fixture
def existing_employee(db_session):
    employee = Employee(
        first_name="Test",
        last_name="Employee",
        email="existing_employee@example.com",
        phone="9876543210",
        salary=Decimal("30000.00"),
        is_active=True
    )

    db_session.add(employee)
    db_session.flush()

    return employee

@pytest.fixture
def linked_employee(db_session, user_factory, auth_headers):
    employee = Employee(
        first_name="Attendance",
        last_name="Tester",
        email="attendance_tester@example.com",
        phone="9876543210",
        salary=Decimal("30000.00"),
        is_active=True
    )
    db_session.add(employee)
    db_session.flush()

    user = User(
        username="attendance_employee",
        email="attendance_employee@example.com",
        password_hash="not_used_in_tests",
        role="employee",
        is_active=True,
        employee_id=employee.id
    )
    db_session.add(user)
    db_session.flush()

    return {
        "employee": employee,
        "user": user,
        "headers": auth_headers(user)
    }
