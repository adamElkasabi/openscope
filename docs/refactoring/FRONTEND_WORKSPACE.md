# Step 14i — workspace account, security and recovery ownership

## Bounded native owners

Only the existing `/account`, `/security` and `/recover` frontend owners move.
No identity/security/accounting policy, API/schema/dependency, session interceptor,
route guard or backend persistence change is bundled. Step 15 mixed-test/harness/
resource closure remains a separate mandatory milestone.

All paths below are under `web/src/app/features/workspace/`:

| Responsibility | Native owner |
| --- | --- |
| Original session wire shape, invitation draft and completion request shapes; existing shared user type composition | `data-access/workspace.models.ts` |
| Member listing/invitation HTTP | `data-access/account.api.ts` |
| Session listing, MFA setup/confirmation, original mutation and revoke HTTP | `data-access/security.api.ts` |
| Recovery/verification request and activation/completion HTTP | `data-access/recovery.api.ts` |
| Original fragment decode, target assignment and pathname-only history scrub; no cached capability copy | `data-access/recovery.capability.ts` |
| Navigation callback token, with implementation supplied by route composition | `data-access/workspace.navigation.ts` |
| Existing fire-and-forget Router effect, provided separately per consuming route | `pages/workspace-navigation.ts` |
| Form/busy/error/notice and original shared-auth orchestration | `state/{account,security,recover}.state.ts` |
| Service-independent typed inputs/intents and complete original markup | `components/{account,security,recover}-view.ts` / `.html` |
| Explicit data/intent bindings and per-route providers only | `pages/{account,security,recover}.ts` |

The three exhausted `web/src/app/pages/` files are deleted, not forwarded. The
existing shared `core/auth/AuthService` remains the session authority; there is no
second session store or copied login/logout/refresh transport. Guards/interceptors,
shared auth models, root shell, browser projects and generated API bytes stay intact.

## Preserved behavior and deliberate non-fixes

- Account initialization refreshes shared auth before listing members for admins
  only. Login/register sends all raw original fields, clears password/TOTP only on
  success, uses verification-property presence, retains the exact notice and routes
  successful users to overview. Failures preserve original fields/shared-user state.
- Invitations send only email/role, not the legacy draft password field. Success
  replaces the whole draft, sets the original notice/busy state then loads members.
  The original nested draft remains mutable by the view; this is intentionally not
  replaced with a new immutable-draft policy. Logout does not add a busy transition,
  navigation or field cleanup; success clears shared user and local members only.
- Security refreshes auth before sessions. A signed-out refresh does not newly clear
  already displayed sessions. Setup/confirm keep exact raw payloads, key/code clear
  order, returned recovery-code display and subsequent auth/session refresh order.
- Password changes use only the original empty-code-to-null conversion. Disable
  keeps the raw code, including empty string. Successful mutation clears only the
  five original mutation drafts and recovery codes, then refreshes. Setup key and
  setup/confirmation fields retain their original lifetime. Revoke still has no
  new busy/error-clear transition; only success clears shared user and navigates.
- Recovery captures first fragment values exactly once per route initialization.
  The adapter assigns token/action into that route's state before the original
  `history.replaceState(null, '', location.pathname)`: this intentionally drops
  query/history state, unlike supplier-portal scrubbing. Empty token does not scrub.
  No auto-completion occurs, and no second cached token or browser persistence is
  added. A recreated route cannot recover a scrubbed capability.
- Request/completion retain exact paths, raw values, dispatch and body rules:
  verify sends only token; activate/reset retain raw password and the original
  empty-code-to-null rule. Success clears token/password/code and sets completion;
  errors retain them for retry. Capability values occur in bodies, not URLs/headers.
- All roles/controls, labels, accessibility, password/code constraints, disabled-
  auth/shared-data warning, activation/SMTP wording, SQLite isolation warning,
  one-time key/recovery-code language and MFA/non-bypass caveats are retained.
- No retry, deduplication, latest-wins counter, cancellation, destruction cleanup,
  normalization, new error precedence or extra secret clearing is introduced. The
  original overlaps, late callbacks, pending busy/notice behavior and fire-and-
  forget navigation after route destruction are preserved, not silently fixed.

## Independent reference and enforcement

**58 independent tests in four files passed against unchanged original pages**
before extraction. Assertions, frozen auth/session interfaces and synthetic
fixtures are retained. Harness imports/state lookup and type-only session projection
change; one unused destructured binding/import is removed for lint, not assertions.
Initial presentation probes were corrected against original production to drive
real DOM input or use a fresh fragment-based fixture rather than mutate a plain
field and expect zoneless rendering to update automatically.

**15 native-owner tests** cover standalone exact HTTP operations/body identity,
per-call capabilities, assignment-before-scrub effects with no cached copy,
provider-independent views/scalar intents and original invitation draft identity,
per-route state/shared AuthService ownership, route recreation and unchanged
post-destruction callbacks/navigation. Complete boundary controls total **321**.

The **156-check source audit** compares entire original method/initializer/callback
ASTs apart from enumerated owner rewiring, exact HTTP/browser/navigation effects,
wire shapes, full templates/routing ASTs and every explicit route binding. All
**201 unrelated frontend files and 505 backend/test/example blobs are byte-identical**
to completed local 14h `e462efe0f0dde99a71dc84e569c46bb152473c58`.

Semantic lint and whole-tree ownership reject HTTP/state/routes/service injection
in presentation, HTTP/navigation/browser implementations in state, unrelated
feature shortcuts, inward core/shared dependencies, exhausted root paths and
root HTTP services consuming a route capability or shared auth state. Shared
AuthService composition is explicit in account/security state; recovery does not
inject it. Navigation implementation belongs to the route provider, not state.

## Baselines and remaining work

At milestone start, actual remote main was still 14g
`b827d655e024b8724311da3c784b72402adf778c`. During verification the user pushed 14h
as `eb4636328918e8aa07a96bfd584294c81d02dc7e`; its tree was fetched and verified
identical to local 14h. The exact-SHA hosted CI summary reports Success (7m 5s),
which is baseline evidence, not hosted CI for new 14i. The final deletion-aware
patch targets that **actual pushed 14h main**, so it contains only the 14i delta.
The full ZIP retains all completed prior milestones. Source preservation measured
against local 14h therefore also applies to the tree-identical user 14h baseline.
The release report records final packaged identity and observed gate results.
No push or deployment is performed by this milestone.

All planned 14a–14i feature ownership rows are now implemented; that is not a claim
that the complete refactor is finished. **Step 15 remains mandatory**, including
actual remaining flat-test moves after shared helper extraction, E2E/harness/
resource/lifecycle closure, CI and contributor documentation without dropping tests
or suppressing warnings. Raw logs/JUnit/JSON stay ignored/local or in the separate
evidence archive, never tracked as production documentation.
