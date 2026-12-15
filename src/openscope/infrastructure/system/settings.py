"""Runtime configuration, read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

_REPO_EXAMPLES = Path(__file__).resolve().parents[4] / "examples"


def _paths(value: str | None) -> list[Path]:
    """Retain ordered comma-separated path parsing without expanding or resolving paths."""
    return [Path(p.strip()) for p in (value or "").split(",") if p.strip()]


DEFAULT_DATASETS = ("desnz-2024", "desnz-2025", "desnz-2026", "useeio-1.3", "eea-electricity")


@dataclass
class Settings:
    """Retain mutable runtime configuration and the existing environment contract.

    OPENSCOPE_DB_URL        SQLAlchemy URL            (default: sqlite:///./openscope.db)
    OPENSCOPE_DATASETS      bundled factor datasets   (default: desnz-2024..2026,useeio-1.3)
    OPENSCOPE_FACTOR_FILES  extra factor CSVs, comma-separated
    OPENSCOPE_RULE_FILES    extra classification rule CSVs, comma-separated
    OPENSCOPE_DEMO_DIR      folder with demo data     (default: the repo's examples/)
    OPENSCOPE_STATIC_DIR    built Angular app to serve at /
    OPENSCOPE_LLM           "1" to allow Claude classification (needs ANTHROPIC_API_KEY)
    OPENSCOPE_LLM_MODEL     model id                  (default: claude-opus-5-5)
    OPENSCOPE_CORS_ORIGINS  comma-separated origins for local frontend development
    OPENSCOPE_PUBLIC_DEMO   "1" for a public demo: loads demo data at startup, shows a banner
                            that data is public and temporary, disables deletes, limits
                            uploads to 1 MB, rate-limits writes per visitor and caps stored
                            visitor uploads (oldest removed first)
    OPENSCOPE_DEMO_WRITE_LIMIT  writes per visitor per 10 minutes in the public demo (default 30)
    """

    frame_ancestors: str | None = None
    auth_enabled: bool = True
    cookie_secure: bool = True
    registration_enabled: bool = False
    require_mfa: bool = True
    require_verified_email: bool = True
    security_key: str | None = None
    public_url: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = True
    mail_from: str | None = None
    evidence_scanner: str | None = None
    db_auto_migrate: bool = False
    session_hours: int = 12
    db_url: str = "sqlite:///./openscope.db"
    datasets: list[str] = field(default_factory=lambda: list(DEFAULT_DATASETS))
    factor_files: list[Path] = field(default_factory=list)
    rule_files: list[Path] = field(default_factory=list)
    demo_dir: Path | None = None
    static_dir: Path | None = None
    llm_enabled: bool = False
    llm_model: str = "claude-opus-5-5"
    public_demo: bool = False
    demo_write_limit: int = 30  # write requests per visitor per window (public demo)
    demo_write_window_seconds: float = 600.0
    demo_max_uploads: int = 25  # visitor inventories / ledger runs kept (public demo)
    cors_origins: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> Settings:
        """Read the current environment with the existing defaults and error precedence."""
        env = os.environ
        demo_env = env.get("OPENSCOPE_DEMO_DIR")
        demo_dir = (
            Path(demo_env) if demo_env else (_REPO_EXAMPLES if _REPO_EXAMPLES.is_dir() else None)
        )
        public_demo = env.get("OPENSCOPE_PUBLIC_DEMO") == "1"
        auth_enabled = env.get("OPENSCOPE_AUTH_ENABLED", "0" if public_demo else "1") == "1"
        if not auth_enabled and not public_demo and env.get("OPENSCOPE_ALLOW_SHARED_MODE") != "1":
            raise ValueError("Unauthenticated mode requires OPENSCOPE_ALLOW_SHARED_MODE=1")
        s = cls(
            frame_ancestors=env.get("OPENSCOPE_FRAME_ANCESTORS"),
            auth_enabled=auth_enabled,
            require_mfa=env.get("OPENSCOPE_REQUIRE_MFA", "1") == "1",
            require_verified_email=env.get("OPENSCOPE_REQUIRE_VERIFIED_EMAIL", "1") == "1",
            security_key=env.get("OPENSCOPE_SECURITY_KEY"),
            public_url=env.get("OPENSCOPE_PUBLIC_URL"),
            smtp_host=env.get("OPENSCOPE_SMTP_HOST"),
            smtp_port=int(env.get("OPENSCOPE_SMTP_PORT", "587")),
            smtp_username=env.get("OPENSCOPE_SMTP_USERNAME"),
            smtp_password=env.get("OPENSCOPE_SMTP_PASSWORD"),
            smtp_starttls=env.get("OPENSCOPE_SMTP_STARTTLS", "1") == "1",
            mail_from=env.get("OPENSCOPE_MAIL_FROM"),
            evidence_scanner=env.get("OPENSCOPE_EVIDENCE_SCANNER"),
            db_auto_migrate=env.get("OPENSCOPE_DB_AUTO_MIGRATE") == "1",
            cookie_secure=env.get("OPENSCOPE_COOKIE_SECURE", "1") == "1",
            registration_enabled=env.get("OPENSCOPE_REGISTRATION_ENABLED", "0") == "1",
            db_url=env.get("OPENSCOPE_DB_URL", cls.db_url),
            datasets=[
                d.strip()
                for d in env.get("OPENSCOPE_DATASETS", ",".join(DEFAULT_DATASETS)).split(",")
                if d.strip()
            ],
            factor_files=_paths(env.get("OPENSCOPE_FACTOR_FILES")),
            rule_files=_paths(env.get("OPENSCOPE_RULE_FILES")),
            demo_dir=demo_dir,
            static_dir=Path(env["OPENSCOPE_STATIC_DIR"])
            if env.get("OPENSCOPE_STATIC_DIR")
            else None,
            llm_enabled=env.get("OPENSCOPE_LLM") == "1",
            public_demo=env.get("OPENSCOPE_PUBLIC_DEMO") == "1",
            demo_write_limit=int(env.get("OPENSCOPE_DEMO_WRITE_LIMIT", cls.demo_write_limit)),
            llm_model=env.get("OPENSCOPE_LLM_MODEL", cls.llm_model),
            cors_origins=[
                o.strip() for o in env.get("OPENSCOPE_CORS_ORIGINS", "").split(",") if o.strip()
            ],
        )
        s.add_demo_defaults()
        return s

    def add_demo_defaults(self) -> None:
        """When demo data is available, load its example classification rules too."""
        if self.demo_dir is None:
            return
        rules = self.demo_dir / "classification_rules_example.csv"
        if rules.is_file() and rules not in self.rule_files:
            self.rule_files.append(rules)
