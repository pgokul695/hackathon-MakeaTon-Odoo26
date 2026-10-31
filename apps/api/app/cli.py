"""
Command line interface for Brightloop management tasks:
- create-admin: Create an initial system administrator
- preview-emails: Render all Jinja2 email templates to HTML files for inspection
"""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.core.security import hash_password, validate_password_policy
from app.db.session import SessionLocal
from app.models.user import UserRole
from app.repositories import user_repo
from app.services.email.email_service import email_service


def auto_bootstrap_admin(session_factory=None) -> None:
    """
    Automatically creates the initial admin user on startup IF:
    1. No active admin currently exists in the database, AND
    2. ADMIN_EMAIL and ADMIN_PASSWORD are provided in configuration/environment.
    """
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        return

    factory = session_factory or SessionLocal
    with factory() as session:
        active_admins = user_repo.count_active_admins(session)
        if active_admins > 0:
            return

        email = settings.ADMIN_EMAIL.strip().lower()
        password = settings.ADMIN_PASSWORD

        # Validate password policy
        unmet = validate_password_policy(password)
        if unmet:
            logger.error(
                "Cannot bootstrap initial admin user: password does not satisfy policy. "
                f"Unmet rules: {unmet}"
            )
            return

        existing_user = user_repo.get_by_email(session, email)
        if existing_user:
            logger.warning(
                f"User with bootstrap email {email} already exists; skipping auto-bootstrap."
            )
            return

        hashed = hash_password(password)
        now = datetime.now(UTC)
        admin = user_repo.create_user(
            session=session,
            email=email,
            password_hash=hashed,
            full_name="System Administrator",
            role=UserRole.ADMIN,
            is_active=True,
            email_verified_at=now,
        )
        session.commit()
        logger.info(
            f"Successfully auto-bootstrapped initial admin user: {admin.email} (id={admin.id})"
        )


def create_admin_command(args: argparse.Namespace) -> None:
    """CLI command to create a new administrator interactively or via arguments."""
    setup_logging(settings.LOG_LEVEL)

    email = (args.email or settings.ADMIN_EMAIL or "").strip().lower()
    name = (args.name or "System Administrator").strip()
    password = args.password or settings.ADMIN_PASSWORD or ""

    if not email:
        email = input("Enter admin email: ").strip().lower()
    if not password:
        import getpass

        password = getpass.getpass("Enter admin password: ")

    unmet = validate_password_policy(password)
    if unmet:
        print("\n[ERROR] Password does not satisfy policy:")
        for rule in unmet:
            print(f"  - {rule}")
        sys.exit(1)

    with SessionLocal() as session:
        existing = user_repo.get_by_email(session, email)
        if existing:
            print(f"\n[ERROR] A user with email '{email}' already exists.")
            sys.exit(1)

        hashed = hash_password(password)
        admin = user_repo.create_user(
            session=session,
            email=email,
            password_hash=hashed,
            full_name=name,
            role=UserRole.ADMIN,
            is_active=True,
            email_verified_at=datetime.now(UTC),
        )
        session.commit()
        print(f"\n[SUCCESS] Created administrator account: {admin.email} (ID: {admin.id})")


def preview_emails_command(args: argparse.Namespace) -> None:
    """Renders all Jinja2 email templates to static HTML files for visual review."""
    output_dir = Path(args.output or "dist/email_previews").resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    sample_contexts = {
        "verify_email": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "token": "sample-token-verify-1234567890abcdef",
        },
        "welcome": {
            "name": "Jane Doe",
            "email": "jane@example.com",
        },
        "password_reset": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "token": "sample-token-reset-1234567890abcdef",
        },
        "password_changed": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "changed_at": datetime.now(UTC).strftime("%B %d, %Y at %H:%M UTC"),
        },
        "staff_invite": {
            "name": "Alex Smith",
            "email": "alex@example.com",
            "role": "Staff Specialist",
            "inviter_name": "Sarah Connor (Admin)",
            "token": "sample-token-invite-1234567890abcdef",
        },
    }

    print(f"\nRendering email previews to: {output_dir}")
    for template_name, context in sample_contexts.items():
        html_out, text_out = email_service.render(template_name, context)

        html_file = output_dir / f"{template_name}.html"
        text_file = output_dir / f"{template_name}.txt"

        html_file.write_text(html_out, encoding="utf-8")
        text_file.write_text(text_out, encoding="utf-8")
        print(f"  ✓ {template_name} -> {html_file.name} / {text_file.name}")

    print("\nPreview generation complete. Open any .html file in your browser to inspect.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Brightloop CLI tools")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # create-admin
    admin_parser = subparsers.add_parser("create-admin", help="Create an administrator user")
    admin_parser.add_argument("--email", help="Administrator email address")
    admin_parser.add_argument("--password", help="Administrator password")
    admin_parser.add_argument("--name", help="Administrator full name")

    # preview-emails
    email_parser = subparsers.add_parser(
        "preview-emails", help="Render email templates for preview"
    )
    email_parser.add_argument(
        "--output", help="Output directory path (default: dist/email_previews)"
    )

    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin_command(args)
    elif args.command == "preview-emails":
        preview_emails_command(args)


if __name__ == "__main__":
    main()
