# Classification adapters — COMPLETE (ADR-001 step 5d)

Baseline `177c386` (pipeline checkpoint), itself independently verified and committed
before these changes. The user's faster/larger increment finishes 5c and 5d without
combining unchecked stages or adding a generic service/use-case layer.

## Completed ownership

- Concrete provider code is now `infrastructure/ai/anthropic.py`. LLMClassifier,
  Usage, prompts, schema/catalogue builders, request defaults, batching, response
  handling and counters have one owner. The provider still structurally satisfies
  the existing application-owned Classifier operation; no inheritance is required.
- Ledger CSV aliases, column resolution, default-currency behavior, amount/date/ID
  handling and validation are now `infrastructure/files/classification_ledger.py`.
- Old `classify/llm.py` and `classify/ledger.py` are **exact aliases**, including
  historical explicit helper imports. No compatibility subclasses or second engines.
- API/CLI import canonical adapters directly. SDK environment construction remains
  at the provider edge; factor loading remains outside the classifier.
- The public classification export list is unchanged. Its two concrete adapter
  exports are resolved lazily, with TYPE_CHECKING imports preserving strict static
  types and __dir__ preserving ordinary namespace discovery. This prevents cold
  adapter/facade cycles without a second factory/registry layer.
- Fresh application imports now load **neither the provider adapter/SDK nor ledger
  CSV adapter**. This is a classification-specific property, not a claim that the
  whole legacy root package has finished its architecture migration.

## Typing changes and unchanged behavior

Migrating the provider into the strict infrastructure docs/annotation gate exposed
its old direct Any return/kwargs annotations. They were not ignored or suppressed.
The SDK beta resource and response boundary are opaque `object` values; explicit
dynamic casts remain confined to the concrete adapter. Factory keyword annotations
use a private TypedDict containing the four already-supported constructor settings.
This adds no runtime validation, DTO conversion, option restriction or SDK wrapper.
The application port remains fully typed with LedgerLine/Classification collections.

AST preservation checks normalize these explicit typing bridges only: request and
response data operations, prompts, schema, sanitation, errors and accounting remain
the original policy. The entire ledger module AST is identical excluding docs,
imports and exports. LLMClassifier/Usage constructor and read_ledger signatures
match the originals. from_env's kwargs annotation is more precise; runtime keyword
forwarding is unchanged. Two genuine old provider/usage pickles still load; new
pickles name the canonical adapter module.

Before either provider/ledger edit, captured **21 complete synthetic provider
cases** and **12 ledger CSV cases**. Provider cases compare full request payloads
(including complete prompt/schema text), results, exceptions and every usage field:
batching, catalogue sizes 0/1/200/201, fallback fields on/off, unknown/duplicate IDs,
confidence/category/rationale sanitation, partial/missing results, refusal/token
stops, invalid JSON, missing text/usage, null token counters and request errors.
Ledger cases pin BOM/aliases, explicit mapping, default currency precedence, IDs,
amount/date parsing, duplicates, header-only/empty inputs and exact error origins.

These are compatibility captures, not evidence of live-provider availability,
accuracy or new hardening. Existing unsupported malformed response shapes still
raise their original exceptions. Provider/API errors are not newly translated or
retried. Existing default options are not revalidated. No live SDK/model request,
credentials, customer data or external accuracy claim was involved. A factory test
supplies a local synthetic client instead of environment credentials.

## Preservation evidence

Preservation manifest (local artifact: `evidence/adapters/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)):

- All **397 pre-existing test functions** retained unchanged.
- **139 protected files** byte-identical, including completed domains/application,
  prior adapters/captures, frontend/examples/references, factors and shared policy.
- API/CLI bodies change direct adapter imports/calls only; root public export list
  remains identical. One private options TypedDict is metadata, not a business DTO.
- Four adapter/facade cold import orders and the SDK/ledger-free application import
  pass in separate fresh interpreters and again from the built wheel.
- The before capture was read-only during 5c; Git verifies provider and ledger source
  were byte-identical from `8175845` through `177c386` before the 5d move.

## Final gate

| Gate | Final result |
|---|---|
| Normal single-process pytest | **1,487 passed in 83.74 s; no failures/errors/skips** |
| Actual restricted-role PostgreSQL tests | **8 passed**, included above |
| Strict `mypy src tests` | **170 files, passed** |
| Ruff / format / migrated Google docs and annotations | Passed |
| Fresh OpenAPI / generated TypeScript | **Byte-identical** |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular unit / public browser / workspace browser | **13 / 27 / 5 passed** |
| Factor integrity/provenance manifest | **6 datasets / 9,363 factors, passed** |
| Built wheel / four cold imports / SDK-free application import | Passed |

An initial run was interrupted **before pytest** by a workspace filesystem/cache
failure, which also stopped the temporary test PostgreSQL process. Strict mypy's
cache and a fresh isolated UNIX-socket test PostgreSQL cluster were placed in
`/var/tmp`, and the **entire gate was rerun** with the same assertions and restricted
role fixtures. No tests/checks were skipped or waived. See
environment-recovery.json (local artifact: `evidence/adapters/environment-recovery.json`; see [evidence policy](EVIDENCE_POLICY.md)). Source
preservation was rechecked, and the untouched live demo still returned HTTP 200.

The final built-wheel smoke replays all 21 provider payload/result/usage/error
cases, 12 ledger cases, factory/empty-batch behavior and two original pickles. It
also reruns 17 pipeline captures, 900 status outcomes and the original config pickle.
Evidence: evidence/adapters/ (local artifact: `evidence/adapters/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Classification migration status and next boundary

**Steps 5a–5d complete:** values/rules, memory/review/evaluation, direct pipeline and
its real classifier contract, then concrete provider/remaining ledger adapters.
Temporary public compatibility aliases/conveniences remain intentionally until
later consumer/entry-point cleanup. No extra repositories/use cases/shared modules;
5c added only the one actual single-operation classifier Protocol. The preexisting
adapter-local SDK client Protocol remains there and does not leak into the app.

**Next: planning (6a–6b)** — pathway models/math, then target/report composition and
removing planning-to-disclosure checks coupling, with independent reference gates.
No planning source moves were included here.

Reporting-version/transitional/taxonomy/mapping controls and immutable activity-
evidence lineage remain pending. Mutable review/audit limitations remain documented.
PCAF stays 7 of 10; XBRL stays partial 2024 Set 1 (35 mappings / 20 numeric concepts,
formulas disabled, `filing_compliant=false`). No new methods, coverage, assurance,
revised-taxonomy or filing-compliance claim. Hosted CI, Docker, external Arelle and
deployment were not run. The genuine demo on port 8000 is untouched; commits local.


### Successor checkpoint

Planning 6a–6b is now complete in two separately gated commits; see
[PLANNING_PATHWAYS.md](PLANNING_PATHWAYS.md) and
[PLANNING_TARGETS.md](PLANNING_TARGETS.md). The next boundary is PCAF 7a, not another
classification or planning extraction. The earlier evidence above remains historical.
