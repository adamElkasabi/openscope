"""Temporary old persistence entry point; canonical owners are infrastructure SQLAlchemy modules.

This module only re-exports identical objects. Migrate consumers in later gates;
Step 13 must delete this entry module, not retain it indefinitely.
"""

from openscope.infrastructure.persistence.sqlalchemy.database import Database as Database
from openscope.infrastructure.persistence.sqlalchemy.database import _sqlite_fk_on as _sqlite_fk_on
from openscope.infrastructure.persistence.sqlalchemy.models import ActionToken as ActionToken
from openscope.infrastructure.persistence.sqlalchemy.models import AuditEntry as AuditEntry
from openscope.infrastructure.persistence.sqlalchemy.models import Base as Base
from openscope.infrastructure.persistence.sqlalchemy.models import (
    ClassificationRun as ClassificationRun,
)
from openscope.infrastructure.persistence.sqlalchemy.models import Inventory as Inventory
from openscope.infrastructure.persistence.sqlalchemy.models import LoginSession as LoginSession
from openscope.infrastructure.persistence.sqlalchemy.models import MailOutbox as MailOutbox
from openscope.infrastructure.persistence.sqlalchemy.models import MFAEnrollment as MFAEnrollment
from openscope.infrastructure.persistence.sqlalchemy.models import (
    PcafValuationLock as PcafValuationLock,
)
from openscope.infrastructure.persistence.sqlalchemy.models import PortfolioRow as PortfolioRow
from openscope.infrastructure.persistence.sqlalchemy.models import RateBucket as RateBucket
from openscope.infrastructure.persistence.sqlalchemy.models import ResultLine as ResultLine
from openscope.infrastructure.persistence.sqlalchemy.models import RunLine as RunLine
from openscope.infrastructure.persistence.sqlalchemy.models import SecurityEvent as SecurityEvent
from openscope.infrastructure.persistence.sqlalchemy.models import (
    SupplierCapability as SupplierCapability,
)
from openscope.infrastructure.persistence.sqlalchemy.models import SupplierEvent as SupplierEvent
from openscope.infrastructure.persistence.sqlalchemy.models import (
    SupplierEvidence as SupplierEvidence,
)
from openscope.infrastructure.persistence.sqlalchemy.models import (
    SupplierInventoryLink as SupplierInventoryLink,
)
from openscope.infrastructure.persistence.sqlalchemy.models import (
    SupplierInventoryState as SupplierInventoryState,
)
from openscope.infrastructure.persistence.sqlalchemy.models import (
    SupplierMemoryRow as SupplierMemoryRow,
)
from openscope.infrastructure.persistence.sqlalchemy.models import SupplierQuota as SupplierQuota
from openscope.infrastructure.persistence.sqlalchemy.models import (
    SupplierRequest as SupplierRequest,
)
from openscope.infrastructure.persistence.sqlalchemy.models import TenantOwned as TenantOwned
from openscope.infrastructure.persistence.sqlalchemy.models import User as User
from openscope.infrastructure.persistence.sqlalchemy.models import Workspace as Workspace
from openscope.infrastructure.persistence.sqlalchemy.models import _now as _now
from openscope.infrastructure.persistence.sqlalchemy.sessions import TenantSession as TenantSession
from openscope.infrastructure.persistence.sqlalchemy.sessions import (
    _postgres_scope as _postgres_scope,
)
from openscope.infrastructure.persistence.sqlalchemy.sessions import (
    _tenant_filter as _tenant_filter,
)
from openscope.infrastructure.persistence.sqlalchemy.sessions import _tenant_write as _tenant_write
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant as bind_tenant

__all__ = [
    "Base",
    "TenantOwned",
    "Inventory",
    "ResultLine",
    "ClassificationRun",
    "RunLine",
    "AuditEntry",
    "SupplierMemoryRow",
    "Workspace",
    "User",
    "LoginSession",
    "PortfolioRow",
    "PcafValuationLock",
    "SupplierRequest",
    "SupplierEvent",
    "SupplierEvidence",
    "SupplierQuota",
    "SupplierInventoryState",
    "SupplierInventoryLink",
    "ActionToken",
    "MFAEnrollment",
    "RateBucket",
    "MailOutbox",
    "SecurityEvent",
    "SupplierCapability",
    "TenantSession",
    "Database",
    "bind_tenant",
]
