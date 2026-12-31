
import getpass

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.security import hash_password


def main():
    print("RepoSentry AI - Create Admin Account")

    full_name = input("Full name: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass.getpass("Admin password (minimum 12 characters): ")

    if len(full_name) < 2 or len(full_name) > 100:
        print("Error: Full name must contain 2-100 characters.")
        return

    if len(password) < 12 or len(password) > 128:
        print("Error: Password must contain 12-128 characters.")
        return

    if "@" not in email or len(email) > 255:
        print("Error: Enter a valid email address.")
        return

    with SessionLocal() as db:
        existing_user = db.scalar(
            select(User).where(User.email == email)
        )

        if existing_user:
            print("Error: An account with this email already exists.")
            return

        admin = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()

    print("Admin account created successfully.")


if __name__ == "__main__":
    main()
