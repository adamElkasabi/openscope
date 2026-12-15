"""Temporary RLS compatibility entry; canonical policy ownership is infrastructure.

Step 13 must remove this alias-only module after consumer migration.
"""

from openscope.infrastructure.persistence.sqlalchemy.rls import TENANT_TABLES as TENANT_TABLES
from openscope.infrastructure.persistence.sqlalchemy.rls import install as install
from openscope.infrastructure.persistence.sqlalchemy.rls import verify_runtime as verify_runtime
