"""Trusted operator commands. No unauthenticated bootstrap HTTP endpoint.

python -m openscope.interfaces.cli.manage keygen
python -m openscope.interfaces.cli.manage migrate
python -m openscope.interfaces.cli.manage provision --email admin@example.org --workspace Example
python -m openscope.interfaces.cli.manage deliver-mail

Use a migration-owner DB URL for migrate, runtime app role for ordinary operation.
Never provide passwords on the command line, in URLs or in committed configuration.
"""

from __future__ import annotations

import argparse
import getpass
import json

from cryptography.fernet import Fernet

import openscope.infrastructure.persistence.sqlalchemy.database as db__database
from openscope.composition.identity import context
from openscope.identity.application import provisioning
from openscope.infrastructure.persistence.sqlalchemy.rls import install
from openscope.infrastructure.security import passwords as auth
from openscope.infrastructure.security.passwords import password_hash
from openscope.infrastructure.system.settings import Settings
from openscope.infrastructure.workers.mail import deliver_mail
from openscope.interfaces.api.schemas.identity import Credentials


def provision(database: db__database.Database, *, email: str, workspace: str, password: str) -> str:
    """Run the existing provision boundary with explicit native dependencies."""
    credentials = Credentials(email=email, password=password)
    deps = context(
        database,
        Settings(),
        hash_password=lambda value: password_hash(value),
        match_password=lambda value, encoded: auth.password_matches(value, encoded),
        dummy_hash=auth.DUMMY_HASH,
    )
    return provisioning.provision(
        deps, email=credentials.email, workspace=workspace, password=password
    )


def main() -> None:
    """Run the existing main boundary with explicit native dependencies."""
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
    with db__database.Database(
        settings.db_url,
        initialize=args.command == "migrate" or not settings.db_url.startswith("postgresql"),
    ) as database:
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
            print(
                "Operator attests email ownership was verified out of band. Enroll MFA on sign-in."
            )
        elif args.command == "scan-evidence":
            from openscope.infrastructure.workers.scanning import scan_evidence

            print(json.dumps(scan_evidence(database, settings, args.tenant, maximum=args.maximum)))
        elif args.command == "deliver-mail":
            print(json.dumps(deliver_mail(database, settings)))


if __name__ == "__main__":
    main()
