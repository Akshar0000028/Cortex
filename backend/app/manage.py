"""Interactive bootstrap; passwords never appear in command arguments or logs."""
import argparse
import getpass
from sqlalchemy import select
from .database import SessionLocal, User
from .schemas import Credentials
from .security import password_hash


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['create-user', 'reset-password'])
    parser.add_argument('--email', required=True)
    args = parser.parse_args()
    password = getpass.getpass('Password (at least 10 characters): ')
    if password != getpass.getpass('Confirm password: '):
        parser.error('Passwords do not match')
    body = Credentials(email=args.email, password=password)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == body.email.lower()))
        if args.command == 'create-user':
            if user:
                parser.error('Account already exists')
            db.add(User(email=body.email.lower(), password=password_hash(body.password)))
        else:
            if not user:
                parser.error('Account not found')
            from sqlalchemy import delete
            from .database import Session
            user.password = password_hash(body.password)
            db.execute(delete(Session).where(Session.user_id == user.id))
        db.commit()
    print('Account updated.')


if __name__ == '__main__':
    main()
