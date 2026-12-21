"""Create the first privileged account from a trusted application shell."""

import argparse
from getpass import getpass

from ...database import SessionLocal
from ...models.user import User
from ...routers.auth import bcrypt_context
from ...schemas.users import CreateUserRequest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("--role", choices=["staff", "admin"], default="admin")
    args = parser.parse_args()
    password = getpass("Password: ")
    data = CreateUserRequest(
        username=args.username, password=password, confirm_password=getpass("Confirm password: ")
    )
    with SessionLocal.begin() as db:
        if db.query(User.id).filter(User.username == data.username).first():
            parser.error("Username already exists")
        db.add(User(username=data.username, hashed_password=bcrypt_context.hash(data.password), role=args.role))
    print(f"Created {args.role} account {data.username}.")


if __name__ == "__main__":
    main()
