
from getpass import getpass

from app.database import SessionLocal
from app.models.user import User
from app.core.security import hash_password
from app.models.employee import Employee
from app.models.department import Department

def create_admin():
    db = SessionLocal()

    try:
        existing_admin = db.query(User).filter(
            User.role == "admin"
        ).first()

        if existing_admin:
            print("An Admin account already exists.")
            return

        username = input("Admin username: ").strip()
        email = input("Admin email: ").strip()
        password = getpass("Admin password: ")

        if len(username) < 3:
            print("Username must contain at least 3 characters.")
            return

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if db.query(User).filter(
            (User.username == username) |
            (User.email == email)
        ).first():
            print("Username or email already exists.")
            return

        admin = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="admin"
        )

        db.add(admin)
        db.commit()

        print("Admin account created successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
