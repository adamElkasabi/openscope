"""Application composition root: configuration, adapters, effects, middleware and feature routes.

There are no route handlers or business algorithms here. The lifespan delegates
shutdown to the explicit application database owner.
"""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from openscope import __version__
from openscope.composition.authentication import middleware_bindings
from openscope.composition.identity import context as identity_context
from openscope.composition.lifecycle import application_lifespan
from openscope.infrastructure.files.pcaf_templates import templates
from openscope.infrastructure.persistence.pcaf_snapshots import SqlAlchemySnapshotStore
from openscope.infrastructure.persistence.sqlalchemy import workspace as workspace_repository
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.security import passwords as auth
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.cookies import ResponseCookies
from openscope.interfaces.api.dependencies import (
    DEMO_MAX_UPLOAD_BYTES,
    MAX_UPLOAD_BYTES,
    WorkspaceBindings,
    session_dependency,
    upload_reader,
)
from openscope.interfaces.api.error_mapping import register_handlers
from openscope.interfaces.api.middleware.authentication import AuthMiddleware
from openscope.interfaces.api.middleware.head import HeadToGetMiddleware
from openscope.interfaces.api.middleware.protection import (
    SecurityHeadersMiddleware,
    WriteRateLimitMiddleware,
)
from openscope.interfaces.api.routes import assurance as assurance_routes
from openscope.interfaces.api.routes import classification as classification_routes
from openscope.interfaces.api.routes import consolidation as consolidation_routes
from openscope.interfaces.api.routes import demo as demo_routes
from openscope.interfaces.api.routes import disclosure as disclosure_routes
from openscope.interfaces.api.routes import factors as factors_routes
from openscope.interfaces.api.routes import identity as identity_routes
from openscope.interfaces.api.routes import inventories as inventories_routes
from openscope.interfaces.api.routes import metadata as metadata_routes
from openscope.interfaces.api.routes import pathways as pathways_routes
from openscope.interfaces.api.routes import pcaf as pcaf_routes
from openscope.interfaces.api.routes import suppliers as supplier_routes
from openscope.interfaces.api.routes import xbrl as xbrl_routes
from openscope.interfaces.api.static import mount_spa
from openscope.interfaces.api.supplier_effects import route_bindings
from openscope.interfaces.api.workspace.composition import create_workspace
from openscope.workspace.application import inventories as inventory_cases


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build one application in the accepted order with explicit shutdown ownership."""
    settings = settings or Settings.from_env()
    if settings.auth_enabled and settings.public_demo:
        raise ValueError("Authenticated mode and public demo mode are mutually exclusive")
    database = Database(
        settings.db_url,
        initialize=(not settings.db_url.startswith("postgresql") or settings.db_auto_migrate),
    )
    try:
        if settings.auth_enabled:
            from openscope.infrastructure.persistence.sqlalchemy.rls import verify_runtime

            verify_runtime(database.engine)
        service = create_workspace(settings)
        if settings.public_demo:
            # fresh (ephemeral) database on every start: make sure visitors see data
            with database.sessions() as session:
                service.demo.load_demo(session)

        app = FastAPI(
            lifespan=application_lifespan,
            title="openscope API",
            version=__version__,
            description="Open-source, auditable carbon accounting: GHG Protocol Scope 1, 2 and 3.",
            docs_url="/docs",
            openapi_url="/api/openapi.json",
        )
        app.state.service = service
        app.state.database = database

        from openscope.infrastructure.files import evidence_effects as supplier_evidence
        from openscope.interfaces.api.middleware.evidence import EvidenceBodyLimit

        app.add_middleware(EvidenceBodyLimit, file_limit=lambda: supplier_evidence.FILE_LIMIT)
        app.add_middleware(
            AuthMiddleware, settings=settings, bindings=middleware_bindings(database)
        )
        app.add_middleware(GZipMiddleware, minimum_size=1024)
        app.add_middleware(SecurityHeadersMiddleware, frame_ancestors=settings.frame_ancestors)
        if settings.public_demo:
            app.add_middleware(
                WriteRateLimitMiddleware,
                limit=settings.demo_write_limit,
                window=settings.demo_write_window_seconds,
            )
        if settings.cors_origins:
            app.add_middleware(
                CORSMiddleware,
                allow_origins=settings.cors_origins,
                allow_methods=["*"],
                allow_headers=["*"],
            )
        # Outermost middleware: probes and CDNs send HEAD, and neither FastAPI
        # routes nor the SPA mount register it. Conversion to GET happens before
        # routing, so auth/readiness behavior is identical and only the body is
        # dropped.
        app.add_middleware(HeadToGetMiddleware)

        register_handlers(app)
        get_session = session_dependency(database)

        max_upload = DEMO_MAX_UPLOAD_BYTES if settings.public_demo else MAX_UPLOAD_BYTES

        read_upload = upload_reader(max_upload)
        bindings = WorkspaceBindings(
            service,
            settings,
            get_session,
            read_upload,
            lambda session: workspace_repository.InventoryRepository(session).listing(),
            lambda session: workspace_repository.ClassificationRepository(session).listing(),
            lambda session, inventory_id: workspace_repository.InventoryRepository(
                session
            ).protected(inventory_id),
            lambda session, inventory_id: inventory_cases.delete(
                workspace_repository.InventoryRepository(session),
                inventory_id,
                lookup=lambda value: service.inventories.get_inventory(session, value),
            ),
        )

        app.include_router(
            identity_routes.router(
                identity_context(
                    database,
                    settings,
                    hash_password=lambda value: auth.password_hash(value),
                    match_password=lambda value, encoded: auth.password_matches(value, encoded),
                    dummy_hash=auth.DUMMY_HASH,
                ),
                settings,
                lambda response: ResponseCookies(response, settings),
                lambda: (
                    "postgresql-forced-rls"
                    if database.engine.dialect.name == "postgresql"
                    else "orm-only-sqlite"
                ),
            )
        )
        app.include_router(pcaf_routes.router(get_session, SqlAlchemySnapshotStore, templates))
        app.include_router(xbrl_routes.router(get_session, service))
        supplier_api = APIRouter(prefix="/api")
        supplier_api.include_router(
            supplier_routes.router(route_bindings(database, service, get_session, settings))
        )
        app.include_router(supplier_api)
        app.include_router(metadata_routes.router(bindings))
        app.include_router(factors_routes.router(bindings))
        app.include_router(inventories_routes.router(bindings))
        app.include_router(disclosure_routes.router(bindings))
        app.include_router(pathways_routes.router(bindings))
        app.include_router(classification_routes.router(bindings))
        app.include_router(demo_routes.router(bindings))
        app.include_router(assurance_routes.router(bindings))
        app.include_router(consolidation_routes.router(bindings))

        if settings.static_dir is not None and settings.static_dir.is_dir():
            mount_spa(app, settings.static_dir)
        return app
    except BaseException:
        database.close()
        raise
