"""PostgreSQL defense-in-depth. Install as migration owner; run API as non-bypass role.

Policies stop omitted tenant predicates, including raw SQL. They do NOT protect against
DB administrators, stolen owner credentials or an attacker controlling application code
that can set the session tenant. The authenticated resolver is the trust boundary.
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

TENANT_TABLES = (
    "inventories",
    "result_lines",
    "classification_runs",
    "run_lines",
    "audit_entries",
    "tenant_supplier_memory",
    "pcaf_portfolios",
    "pcaf_valuation_locks",
    "supplier_requests",
    "supplier_events",
    "supplier_evidence",
    "supplier_quotas",
    "supplier_inventory_states",
    "supplier_inventory_links",
    "security_events",
    "period_locks",
    "restatements",
    "entities",
)


def install(engine: Engine) -> None:
    """Install the existing forced tenant policies and additive constraints as migration owner."""
    if engine.dialect.name != "postgresql":
        raise ValueError("RLS requires PostgreSQL")
    with engine.begin() as conn:
        for table in TENANT_TABLES:
            conn.execute(text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))
            conn.execute(text(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY'))
            conn.execute(text(f'DROP POLICY IF EXISTS tenant_boundary ON "{table}"'))
            condition = "tenant_id = nullif(current_setting('openscope.tenant_id', true), '')"
            conn.execute(
                text(
                    f'CREATE POLICY tenant_boundary ON "{table}" AS RESTRICTIVE '
                    f"FOR ALL USING ({condition}) WITH CHECK ({condition})"
                )
            )
            conn.execute(text(f'DROP POLICY IF EXISTS tenant_access ON "{table}"'))
            conn.execute(
                text(
                    f'CREATE POLICY tenant_access ON "{table}" AS PERMISSIVE '
                    "FOR ALL USING (true) WITH CHECK (true)"
                )
            )
        for table in (
            "pcaf_valuation_locks",
            "supplier_events",
            "supplier_inventory_links",
            "period_locks",
            "restatements",
        ):
            for operation in ("UPDATE", "DELETE"):
                policy = f"immutable_{operation.lower()}"
                conn.execute(text(f"DROP POLICY IF EXISTS {policy} ON {table}"))
                conn.execute(
                    text(
                        f"CREATE POLICY {policy} ON {table} AS RESTRICTIVE "
                        f"FOR {operation} USING (false)"
                    )
                )
        # Global capability resolver is populated by the schema owner before normal service.
        conn.execute(
            text(
                "INSERT INTO supplier_capabilities (token_hash, tenant_id, request_id) "
                "SELECT token_hash, tenant_id, id FROM supplier_requests "
                "ON CONFLICT (token_hash) DO NOTHING"
            )
        )
        # The old single-column FK permits a child owned by A to point to B. Add tenant FKs.
        inspector = inspect(conn)
        for parent in (
            "inventories",
            "classification_runs",
            "supplier_requests",
            "supplier_events",
        ):
            constraint = f"{parent}_tenant_identity"
            if constraint not in {c["name"] for c in inspector.get_unique_constraints(parent)}:
                conn.execute(
                    text(
                        f'ALTER TABLE "{parent}" ADD CONSTRAINT "{constraint}" '
                        "UNIQUE (tenant_id, id)"
                    )
                )
        for child, parent, column in (
            ("result_lines", "inventories", "inventory_id"),
            ("run_lines", "classification_runs", "run_id"),
            ("audit_entries", "classification_runs", "run_id"),
            ("supplier_events", "supplier_requests", "request_id"),
            ("supplier_evidence", "supplier_requests", "request_id"),
            ("supplier_inventory_states", "inventories", "root_id"),
            ("supplier_inventory_states", "inventories", "head_id"),
            ("supplier_inventory_links", "inventories", "inventory_id"),
            ("supplier_inventory_links", "inventories", "root_id"),
            ("supplier_inventory_links", "inventories", "parent_id"),
            ("supplier_inventory_links", "supplier_events", "event_id"),
            ("restatements", "inventories", "replacement_inventory_id"),
        ):
            constraint = (
                f"{child}_tenant_parent"
                if child in {"result_lines", "run_lines", "audit_entries"}
                else f"{child}_{column}_tenant"
            )
            if constraint not in {c["name"] for c in inspector.get_foreign_keys(child)}:
                conn.execute(
                    text(
                        f'ALTER TABLE "{child}" ADD CONSTRAINT "{constraint}" '
                        f"FOREIGN KEY (tenant_id, {column}) "
                        f'REFERENCES "{parent}" (tenant_id, id) '
                        + (
                            "ON DELETE CASCADE"
                            if child in {"result_lines", "run_lines", "audit_entries"}
                            else "ON DELETE RESTRICT"
                        )
                    )
                )


def verify_runtime(engine: Engine) -> None:
    """Fail startup, not just a health check, for bypass roles or incomplete policies."""
    if engine.dialect.name != "postgresql":
        return
    with engine.connect() as conn:
        role = conn.execute(
            text(
                "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolreplication "
                "FROM pg_roles WHERE rolname = current_user"
            )
        ).one()
        if any(role):
            raise ValueError("API database role must not be superuser or BYPASSRLS")
        for table in TENANT_TABLES:
            row = conn.execute(
                text(
                    "SELECT c.relrowsecurity, c.relforcerowsecurity, "
                    "pg_has_role(current_user, c.relowner, 'MEMBER') AS owns_table, "
                    "EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname=current_schema() "
                    "AND p.tablename=c.relname AND p.policyname='tenant_boundary' "
                    "AND p.permissive='RESTRICTIVE') AS has_policy "
                    "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE c.relname=:table AND n.nspname=current_schema()"
                ),
                {"table": table},
            ).one_or_none()
            if (
                not row
                or not row.relrowsecurity
                or not row.relforcerowsecurity
                or not row.has_policy
            ):
                raise ValueError(f"Missing forced tenant RLS for {table}; run migrations first")
            if row.owns_table:
                raise ValueError("API role must not own tenant tables or their policies")
