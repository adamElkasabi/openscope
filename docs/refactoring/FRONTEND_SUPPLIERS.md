# Step 14g — supplier workspace and portal frontend ownership

## Bounded native owners

Only the existing supplier workspace and private supplier portal are migrated.
Accounting/allocation policies, backend/schema/security, mail/scanning workers,
dependencies, browser projects and auth/workspace routing rules are unchanged.

All paths below are under `web/src/app/features/suppliers/`:

| Responsibility | Native owner |
| --- | --- |
| Existing workspace request/evidence/history/preview/applied contracts and invitation draft | `data-access/suppliers.models.ts` |
| Existing portal/submission contracts; same-feature evidence shape reused | `data-access/supplier-portal.models.ts` |
| Eleven workspace supplier HTTP operations | `data-access/suppliers.api.ts` |
| Five portal HTTP operations, per-call capability headers and first-file multipart body | `data-access/supplier-portal.api.ts` |
| Origin-relative invitation links, file selection/reset and exact blob-download effects | `data-access/supplier.browser.ts` |
| Original fragment capture and address-bar scrub, provided per portal route | `data-access/supplier-portal.capability.ts` |
| Drafts, busy/error/notice, review/history and allocation/preview/apply/reversal orchestration | `state/suppliers.state.ts` |
| Refresh/first-load draft initialization, attachment/upload/withdraw/download/submit orchestration | `state/supplier-portal.state.ts` |
| Service-independent typed inputs/intents and complete original markup | `components/{suppliers,supplier-portal}-view.{ts,html}` |
| Route-scoped state/capability providers and explicit data/intent bindings | `pages/{suppliers,supplier-portal}.ts` |

The two exhausted `web/src/app/pages/` owners are deleted, not forwarded. The
workspace consumes the existing `InventoryApi.inventories()` rather than duplicating
that endpoint. Its display projection uses the existing inventory wire model's
nullable reporting year: no record is filtered/coerced and full returned JSON stays
visible as before. This corrects the old local type assumption, not runtime policy.

## Preserved behavior and deliberate non-fixes

- Invitation and review drafts retain raw values, defaults and object identity.
  Private links retain origin concatenation, one-time dismissal and existing
  invite-versus-redelivery pending behavior. Review keeps submission/version/note
  binding. Revoke/rotation/queued-delivery messages and refresh order are unchanged.
- Evidence/history loads remain independent; clean-file visibility, filename/blob
  download, anchor click and 1,000 ms URL revocation are unchanged. File upload
  takes only the first file, posts the same multipart body and clears the exact
  input on success or error. Quarantine/scan/size/assurance caveats remain intact.
- Allocation keeps the exact draft and first matching calendar-year inventory/zero
  fallback, opaque JSON body, preview token and exact editor-string stale guard
  (including whitespace). Apply/reversal retain notices, snapshot IDs, history/list
  refresh ordering, immutable-original warnings and explicit review requirements.
- The portal capability is decoded once from the original fragment, retained only
  by that route's in-memory owners and removed from the address bar while preserving
  path/query/history state. Root portal HTTP transport never stores/injects it; each
  call receives it explicitly in the original Authorization header, never a URL.
  Recreating the route after scrubbing does not recover a token from storage.
- Portal initialization still copies only non-null submission values once, retains
  zero/false/empty values, defaults annual dates, and never overwrites a later draft
  on refresh. Only the evidence URL is trimmed/null-normalized on submission.
  Editable statuses, missing-versus-zero, attachment ordering and all caveats stay.
- No latest-wins, destroy cancellation, retry, deduplication, local schema validation,
  new cleanup, error precedence or security policy is bundled. Existing overlap,
  stale-response, busy/error/notice and post-destruction subscription behavior stays.

## Independent reference and enforcement

Before production changes, **57 independent tests in four files passed against the
original pages**. Their executable assertions/models/fixtures remain unchanged;
the shared harness changes only native imports/state lookup. Initial preflight-only
harness issues (blob error flushing and DOM change-detection triggering) were fixed
against the original code, not by altering production behavior.

Fifteen additional native-owner tests cover standalone HTTP and browser adapters,
per-call capability isolation, provider-free views and immutable input intents,
mutable draft identity, nullable inventory years, per-route state/capability scope,
route recreation and the unchanged destruction policy. Semantic ESLint includes
this feature. **215 boundary controls** supplement whole-app AST owner enforcement.

The external **149-check preservation audit** compares entire state initializer/
method/callback ASTs, native HTTP/browser effects, all original wire interfaces,
complete template/routing ASTs and explicit data/intent bindings. **158 unrelated
frontend files and all 505 backend/test/example blobs are byte-identical** to actual
user main `04492ca4af66053ce08e2427c8d59796221f58dc`.

The external acceptance report records observed strict frontend/build/all-browser,
full supported-Python/real-PostgreSQL/static/docs/closure, byte-identical contract
regeneration and exact-source/deletion-aware reconstruction gates. Raw logs/JUnit/
JSON dumps remain ignored/local or in the separate evidence archive, not tracked.
**14h tagging, 14i workspace/account/auth and 15 harness/resource/lifecycle closure
remain independently gated and mandatory.** No push/deployment is included here.
