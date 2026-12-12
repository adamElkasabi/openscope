> Historical first-pass plan, superseded by [the audit](audit/AUDIT.md) and [identity deployment](IDENTITY_DEPLOYMENT.md).

# Implementation plan

Baseline: 872a6e2e57eb5c35a5f38504ae7595b6ef37bc47 (v0.13.0).

Architecture reviewed: reusable Pydantic calculation library; FastAPI service and SQLAlchemy
JSON-document persistence; lazy-loaded standalone Angular pages. Existing disclosure rows
are stable metric keys, suitable for explicit taxonomy mapping.

1. Add isolated PCAF library with explicit asset-class denominator inputs, scope-separated
   output, input validation, trace and exposure-weighted quality. Persist portfolios and
   expose calculation API + dashboard. Do not claim full PCAF certification/coverage.
2. Pin ESRS Set 1 2024 taxonomy (2023-12-22 namespace), verify concepts against official
   schema. Export numeric E1-6 XBRL with entity, duration contexts, comparatives and units.
   Report unmapped rows. Do not invent taxonomy tags or claim ESEF filing compliance.
3. Add optional authenticated deployment mode, retaining explicit legacy/demo operation.
   Use scrypt password hashes, opaque hashed/revocable sessions in HttpOnly SameSite cookies,
   workspace roles, ORM-enforced tenant filters and additive legacy-schema migration.
4. Add tenant-owned supplier requests, hashed expiring bearer invitation links, structured
   primary emissions submissions, and explicit review. No silent replacement of inventories.
5. Test known calculations, invalid numeric inputs, XML facts/contexts, migration,
   authentication lifecycle, tenant isolation (including comparatives/classification memory),
   supplier token expiry/revocation/review and the existing suite. Build frontend and test UI.
