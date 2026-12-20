
from getpass import getpass

from app.database import SessionLocal
from app.models.user import User
from app.models.employee import Employee
from app.models.department import Department
from app.core.security import hash_password


db = SessionLocal()

try:
    username = "employee_test01"

    user = db.query(User).filter(
        User.username == username
    ).first()

    if user is None:
        print("Employee account not found.")

    elif user.role != "employee":
        print("This account is not an employee account.")

    else:
        password = getpass("Enter new password: ")
        confirm_password = getpass("Confirm new password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")

        elif password != confirm_password:
            print("Passwords do not match.")

        else:
            user.password_hash = hash_password(password)
            db.commit()

            print("Employee password reset successfully!")
            print("Username:", user.username)
            print("Employee ID:", user.employee_id)

except Exception as e:
    db.rollback()
    print("Error:", e)

finally:
    db.close()
