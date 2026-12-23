# Step 14h — tagging/XBRL frontend ownership

## Scope and native owners

Only the existing `/tagging` frontend moves. No taxonomy coverage, accounting
method, backend/schema/security policy, dependency or workspace/auth change is
bundled. Step 14i workspace and Step 15 mixed-test/harness closure remain separate.

All paths below are under `web/src/app/features/tagging/`:

| Responsibility | Native owner |
| --- | --- |
| Original catalog, coverage and validation wire interfaces; existing inventory type composition | `data-access/tagging.models.ts` |
| Catalog, coverage, validation and instance/bundle GETs | `data-access/tagging.api.ts` |
| Original object URL, detached anchor, filenames, click and delayed revocation | `data-access/tagging.download.ts` |
| Form parameters, coverage sequencing, validation fingerprint, busy/error and download orchestration | `state/tagging.state.ts` |
| Service-independent typed inputs/intents and complete original markup | `components/tagging-view.ts` / `.html` |
| Explicit input/intent bindings and per-route state provider only | `pages/tagging.ts` |

The exhausted `web/src/app/pages/tagging.ts` is deleted, not forwarded. Inventories
still use the existing native `InventoryApi.inventories()` operation. The lazy
route, auth mode/guards and interceptor policy are unchanged except for its import.

## Preserved contracts and deliberate non-fixes

- Constructor inventory and taxonomy requests remain independent with the same
  shared error signal. Original defaults and catalog/manual-choice wording remain.
- Parameters always contain taxonomy ID, entity identifier and scheme. Prior/base
  IDs use original truthiness; revenue/ETS distinguish null from zero; currency
  uses original truthiness. ETS percentage is divided by 100 without new bounds,
  normalization, trimming or interpretation. The browser's existing URL input
  sanitization still applies to scheme entry.
- Fingerprints remain `JSON.stringify([inventoryId, params()])`. Download requires
  a valid validation result, exact current fingerprint and no busy operation.
  Identifier/scheme edits do not refresh coverage but immediately stale the guard.
- Coverage increments its sequence even without inventory, clears original signals
  and ignores stale success/error responses. It does not newly reset busy or the
  validated fingerprint. Other original field edits still refresh in the same order.
- Validation captures the fingerprint, clears validation/error and sets busy. Its
  response clears busy before the original stale-key check; there is no new request
  counter, cancellation or deduplication. Input change-and-back behavior is retained.
- Instance and bundle downloads preserve captured parameters, blob response,
  `openscope-esrs.xbrl` / `openscope-esrs.zip`, anchor click and 1,000 ms revocation.
  A late successful download is still delivered after input changes. Failure still
  clears busy/validation; Blob errors asynchronously parse JSON detail or use
  `XBRL export failed`, while non-Blob errors retain their message. Existing async
  Blob-error overwrite races and post-destruction subscriptions are not fixed here.
- Full template structure, accessibility, mapped/unmapped facts, raw dimension
  order, validation hashes, calendar/base-year and intensity caveats, partial
  voluntary export/non-filing language and coverage-not-compliance warning remain.
  Independent Arelle/DTS/UTR validation is not newly run inside the request path.

## Independent preservation and enforcement

Before extraction, **37 tests in three files passed against the original page**.
Assertions, synthetic fixtures and frozen original wire interfaces are retained;
only harness imports/native state lookup change. Preflight query-string matchers
and the exact HTTP fallback message were corrected against unchanged production.

**Nine additional native-owner tests** exercise all exact HTTP operations/query
values, provider-independent download effects, service-free view intents and
nonmutation, native state, separate route scopes and unchanged post-destruction
coverage/validation. The URL input test expects the browser's original whitespace
sanitization, not a new view/state normalization policy.

The source preservation audit checks whole method/initializer/callback ASTs apart
from enumerated native owner calls; full HTTP options/browser effects; original
interfaces; complete template/routing ASTs; explicit route bindings; and unchanged
preflight assertions. It reports **79 checks**, **186 unrelated frontend files**
and **505 backend/test/example blobs** unchanged against actual user main
`b827d655e024b8724311da3c784b72402adf778c`.

Semantic ESLint and complete-tree import/owner checks prohibit transport/state/
route/service injection in views; HTTP and browser effects in state; cross-feature
shortcuts outside explicit inventory composition; inward core/shared imports; and
old-page imports. Blob type inspection in the original async error handling is
allowed, unlike browser Blob construction/download effects. Positive and negative
controls bring the complete boundary suite to **262 cases**.

Raw test logs, JUnit and machine audit JSON stay ignored/local and in the separate
evidence archive, not tracked production source. The release acceptance report is
the source for observed full gate results and exact packaged commit/tree identity.
