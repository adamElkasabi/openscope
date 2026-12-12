"""Trusted operator commands. No unauthenticated bootstrap HTTP endpoint.

python -m openscope.api.manage keygen
python -m openscope.api.manage migrate
python -m openscope.api.manage provision --email admin@example.org --workspace Example
python -m openscope.api.manage deliver-mail

Use a migration-owner DB URL for migrate, runtime app role for ordinary operation.
Never provide passwords on the command line, in URLs or in committed configuration.
"""

from __future__ import annotations

import argparse
import getpass
import json
import secrets

from cryptography.fernet import Fernet
from sqlalchemy import select

from openscope.api import db
from openscope.api.auth import Credentials, password_hash
from openscope.api.identity_security import audit, deliver_mail
from openscope.api.rls import install
from openscope.api.settings import Settings


def provision(database: db.Database, *, email: str, workspace: str, password: str) -> str:
    credentials = Credentials(email=email, password=password)
    if not workspace.strip():
        raise ValueError("Workspace name is required")
    with database.sessions() as session:
        if session.scalar(select(db.User).where(db.User.email == credentials.email)):
            raise ValueError("Account already exists")
        row = db.Workspace(id=secrets.token_hex(16), name=workspace)
        session.add(row)
        session.flush()
        user = db.User(
            id=secrets.token_hex(16),
            tenant_id=row.id,
            email=credentials.email,
            password_hash=password_hash(password),
            role="admin",
            email_verified=True,
            is_active=True,
        )
        session.add(user)
        session.flush()
        audit(session, user, "workspace.operator_provisioned")
        session.commit()
        return row.id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("keygen")
    sub.add_parser("migrate")
    sub.add_parser("deliver-mail")
    scan = sub.add_parser("scan-evidence")
    scan.add_argument("--tenant", required=True, help="Trusted operator-selected workspace ID")
    scan.add_argument("--maximum", type=int, default=20, choices=range(1, 101))
    p = sub.add_parser("provision")
    p.add_argument("--email", required=True)
    p.add_argument("--workspace", required=True)
    args = parser.parse_args()
    if args.command == "keygen":
        print(Fernet.generate_key().decode())
        return
    settings = Settings.from_env()
    database = db.Database(
        settings.db_url,
        initialize=args.command == "migrate" or not settings.db_url.startswith("postgresql"),
    )
    if args.command == "migrate":
        if database.engine.dialect.name == "postgresql":
            install(database.engine)
        database.backfill_supplier_history()
        print("Schema migrated. Use a separate non-owner, NOBYPASSRLS application role.")
    elif args.command == "provision":
        first = getpass.getpass("Initial administrator password: ")
        if first != getpass.getpass("Confirm password: "):
            parser.error("Passwords do not match")
        print(
            "Workspace provisioned:",
            provision(database, email=args.email, workspace=args.workspace, password=first),
        )
        print("Operator attests email ownership was verified out of band. Enroll MFA on sign-in.")
    elif args.command == "scan-evidence":
        from openscope.api.supplier_evidence import scan_evidence

        print(json.dumps(scan_evidence(database, settings, args.tenant, maximum=args.maximum)))
    elif args.command == "deliver-mail":
        print(json.dumps(deliver_mail(database, settings)))


if __name__ == "__main__":
    main()
