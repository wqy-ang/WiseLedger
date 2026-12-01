"""Provision the fixed WiseLedger administrator account with an administrator password."""

from getpass import getpass

from sqlalchemy import select

from backend.app.database import get_session_factory
from backend.app.models.ledger import User
from backend.app.services.auth import ADMIN_USERNAME, hash_password, verify_password


def ensure_admin(password: str) -> str:
    if not 8 <= len(password) <= 128:
        raise ValueError("The administrator password must contain 8 to 128 characters.")

    with get_session_factory()() as db:
        existing = db.scalar(select(User).where(User.username == ADMIN_USERNAME))
        if existing is not None:
            if existing.role == "admin" and verify_password(password, existing.password_hash):
                return "Administrator account is already configured."
            raise ValueError("The reserved username is already in use. No account was changed.")

        db.add(User(username=ADMIN_USERNAME, password_hash=hash_password(password), role="admin"))
        db.commit()
    return "Administrator account created with an Argon2id password hash."


if __name__ == "__main__":
    secret = getpass("Administrator password: ")
    if getpass("Confirm administrator password: ") != secret:
        raise SystemExit("Passwords do not match.")
    try:
        print(ensure_admin(secret))
    except ValueError as error:
        raise SystemExit(str(error)) from None
