"""Temporary compatibility aliases for the canonical reporting XBRL catalog.

Reviewed profile/mapping policy lives in reporting.domain.xbrl_catalog. Historical
Mapping pickles and legacy imports resolve to that one owner. Delete this module
at Step 13 after remaining import consumers and release guidance are migrated.
"""

from openscope.reporting.domain.xbrl_catalog import (
    BASE_AXIS,
    BASE_MEMBER,
    BIOGENIC,
    CATEGORY_AXIS,
    CATEGORY_MEMBERS,
    CURRENCIES,
    ENTRY_POINT,
    LIMITATIONS,
    MAPPING_VERSION,
    MAPPINGS,
    PACKAGE_SHA256,
    PACKAGE_URL,
    TAXONOMY,
    TAXONOMY_ID,
    UNMAPPED,
    UTR_SHA256,
    UTR_URL,
    Mapping,
    catalog,
    require_taxonomy,
)

__all__ = [
    "TAXONOMY_ID",
    "TAXONOMY",
    "ENTRY_POINT",
    "PACKAGE_URL",
    "PACKAGE_SHA256",
    "MAPPING_VERSION",
    "UTR_URL",
    "UTR_SHA256",
    "CATEGORY_AXIS",
    "BASE_AXIS",
    "BASE_MEMBER",
    "CURRENCIES",
    "MAPPINGS",
    "BIOGENIC",
    "CATEGORY_MEMBERS",
    "UNMAPPED",
    "LIMITATIONS",
    "Mapping",
    "require_taxonomy",
    "catalog",
]
