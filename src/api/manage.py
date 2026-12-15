"""Command-line account tools, for the person who runs the server.

    python -m src.api.manage create-admin --email you@example.com --name "Your Name"
    python -m src.api.manage reset-two-factor --email you@example.com
    python -m src.api.manage list-admins

In Docker, put `docker compose exec api` in front. The password is typed at a hidden
prompt (or piped in with --password-stdin); it is never a command-line argument, so
it doesn't end up in shell history.
"""
import argparse
import getpass
import sys

from sqlalchemy import delete, select, update

from . import security
from .auth import clean_name, normalise_email, utcnow, Problem
from .db import session_factory
from .models import AuditEvent, Business, User, UserSession


def _password(email: str, name: str, from_stdin: bool) -> str:
    while True:
        if from_stdin:
            pw = sys.stdin.readline().rstrip("\n")
        else:
            pw = getpass.getpass("Password: ")
            if getpass.getpass("Same password again: ") != pw:
                print("The two passwords are different. Try again.")
                continue
        problems = security.password_problems(pw, email, name)
        if not problems:
            return pw
        print("\n".join(problems))
        if from_stdin:
            sys.exit(1)


def create_admin(email: str, name: str, from_stdin: bool) -> None:
    try:
        email, name = normalise_email(email), clean_name(name)
    except Problem as p:
        sys.exit("; ".join(p.problems))
    with session_factory()() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            user.is_admin, user.is_active = True, True
            user.email_verified_at = user.email_verified_at or utcnow()
            print(f"{email} already had an account; it is now an admin.")
        else:
            user = User(email=email, name=name, password_hash=security.hash_password(_password(email, name, from_stdin)),
                        is_admin=True, email_verified_at=utcnow())
            db.add(user)
            db.flush()
            print(f"Created admin {email}.")
        adopted = db.execute(update(Business).where(Business.owner_id.is_(None)).values(owner_id=user.id)).rowcount
        db.add(AuditEvent(event="admin_created_from_command_line", user_id=user.id, email=email))
        db.commit()
        if adopted:
            print(f"{adopted} business(es) made before accounts existed now belong to {email}.")
        if not user.totp_enabled:
            print("Log in at the web app; it will ask you to set up two-factor sign-in first.")


def reset_two_factor(email: str) -> None:
    with session_factory()() as db:
        user = db.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None:
            sys.exit(f"No account for {email}.")
        user.totp_enabled, user.totp_secret, user.recovery_codes, user.totp_last_step = False, None, None, None
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.add(AuditEvent(event="two_factor_reset_from_command_line", user_id=user.id, email=user.email))
        db.commit()
        print(f"Two-factor sign-in is off for {user.email}. They'll set it up again at the next log-in"
              + (" (required for admins)." if user.is_admin else "."))


def list_admins() -> None:
    with session_factory()() as db:
        for u in db.scalars(select(User).where(User.is_admin).order_by(User.created_at)):
            state = "active" if u.is_active else "turned off"
            print(f"{u.email}  {u.name}  {state}, two-factor {'on' if u.totp_enabled else 'off'}")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="python -m src.api.manage", description="Account tools for the server's owner.")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create-admin", help="create an admin, or make an existing account an admin")
    c.add_argument("--email", required=True)
    c.add_argument("--name", required=True)
    c.add_argument("--password-stdin", action="store_true", help="read the password from standard input")
    r = sub.add_parser("reset-two-factor", help="turn off two-factor for an account (lost phone)")
    r.add_argument("--email", required=True)
    sub.add_parser("list-admins", help="list admin accounts")
    args = p.parse_args(argv)
    if args.command == "create-admin":
        create_admin(args.email, args.name, args.password_stdin)
    elif args.command == "reset-two-factor":
        reset_two_factor(args.email)
    else:
        list_admins()


if __name__ == "__main__":
    main()
