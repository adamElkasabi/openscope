# Step 13a — actual root I/O removal

**This is the first independently gated Step 13 checkpoint, not completion of
Step 13.** It closes the remaining root activity/result I/O implementation and
removes its old import path, rather than adding another compatibility module.

## Actual ownership and deletion

| Removed `openscope.io` symbol | Canonical owner |
|---|---|
| `ACTIVITY_COLUMNS`, `read_activities` | `openscope.infrastructure.files.activities` |
| `RESULT_COLUMNS`, `write_results` | `openscope.infrastructure.files.results` |
| `dumps_json` | `openscope.infrastructure.serialization.json_output` |

`src/openscope/io.py` is **deleted**. There is no replacement `io/` package, alias,
module import hook, fake `__module__`, sys.modules injection or root-facade shortcut.
Absence/import-negative gates protect both source and fresh installed wheels.
The JSON adapter's `_json_default` remains private to its owner.

All six existing consumer files migrate directly: the real CLI (including its
function-local activity-column import), Service upload ingestion, quality contract,
Category 3 tests, energy tests and mixed inventory/I/O/CLI regression file. Existing
behavioral test functions/assertions and production algorithms stay unchanged;
only imports change. The mixed file remains explicit Step 15 ownership debt rather
than being misleadingly relabeled as a pure unit test in this checkpoint.

## Deliberate import and function-pickle break

Update downstream imports before adopting this **development checkpoint**:

```python
from openscope.infrastructure.files.activities import ACTIVITY_COLUMNS, read_activities
from openscope.infrastructure.files.results import RESULT_COLUMNS, write_results
from openscope.infrastructure.serialization.json_output import dumps_json
```

`import openscope.io` and `from openscope.io import ...` now raise
`ModuleNotFoundError`. This is an intentional Step 13 old-path break, not a missing
wheel file to work around by restoring a shim. The small intentional top-level
library facade remains; it does not export these file/serialization operations.

Historical **function-object pickles** referencing `openscope.io.read_activities`,
`write_results` or `dumps_json` also deliberately fail with that missing module.
Rebind known application callables to their new owner/re-create a callable registry
in trusted application code; no generic pickle remapper is provided. Never unpickle
untrusted input. Ordinary activity/result CSV files, JSON documents and stored
accounting/PCAF/supplier snapshots are **data**, not those function-object pickles:
their format/interpretation is not migrated or silently reinterpreted here. Native
function-object round trips preserve genuine new ownership without forged metadata.

The existing project version remains 0.15.0; this source/wheel verification is not
a claim of a newly published backwards-compatible release. Final Step 13 release/
version guidance must consolidate all deliberately removed import paths.

## Preserved behavior and limits

- Reader: same `utf-8-sig`, newline handling, required-header set/sorted error,
  DictReader behavior, stripping/empty-value omission, model validation and chained
  error text. Reported row numbers retain original enumerated-record semantics,
  not a newly promised physical-line count for quoted multiline records.
- Unknown/duplicate/unheaded/ragged input columns and existing date/price-year/
  scope/category/method behavior remain. No new validation or supported method is
  added. Activity-column export order is unchanged, including existing omissions.
- Writer: same mutable ordered columns, UTF-8/CSV CRLF/quoting, enum/null/empty
  formatting, six-place CO2e and nine-place gas rounding, gas insertion order,
  trace joining and standard Python floating rounding. No new rounding model,
  spreadsheet sanitization or interpretation is introduced.
- Writer opens/truncates before iteration, writes its header even for an empty
  stream and remains **non-atomic**. Generator/row failures preserve original
  partial-file effects and iteration order; no buffering/retry/rollback policy
  is silently added to a behavior-preserving move.
- JSON: same indentation/escaping, date/datetime ISO values, tuple handling and
  standard-library errors. Existing `NaN`/`Infinity` output is retained: this is
  **not** a new strict RFC-JSON encoder. Unsupported-key TypeError wording differs
  by Python version and remains tested verbatim.
- Native modules import only standard libraries and their required domain/shared
  model/error types. They import no API/CLI/Settings/HTTP/SQL/provider owner and do
  not load application data at import time. Installed dependency metadata discovery
  is allowed in the cold-import harness; application data reads are not.
- Root facade transitive dataset imports remain later Step 13 debt, not falsely
  declared fixed by these three explicit owners. No accounting formula, schema,
  dataset/resource, console syntax, generated API contract or frontend source changes.

## Genuine before-edit references and preservation

Final captures assert pristine accepted 12c commit
`a02e80ea8069077d363c272caed2cd02d55b3a23`. **55 contracts** pass before production
edits on all three supported Pythons. They preserve full model values, column and
signature metadata, exact bytes, iteration/partial-write effects and complete
error classes/messages/causes. **54** cases are identical across interpreters; the
single real JSON TypeError wording difference is preserved per interpreter, not
normalized away. See fixture provenance for raw and combined hashes and bounds.
Independent pristine archives re-run those same 55 contracts, with only helper
imports restored to the actual old owner in the archive.

**19** architecture/deletion/cold/negative/consumption/pickle checks make **74** new
checks in total. The independent source audit compares all four original functions
and two column constants executable-AST-for-AST, with only documentation summaries
added to previously undocumented public functions and explicit new `__all__`.
It checks six consumers' complete AST after only exact owner-import mapping and
contiguous-import sorting; every production body and existing assertion stays the
same. **634 other baseline files are byte-identical.** No frozen reference or
existing behavioral expectation is rewritten. The existing infrastructure full
D/ANN gate covers all three new owners without a new redundant CI exception.

## Verification and next Step 13 gates

Required acceptance remains the complete single-process Python 3.11/3.12/3.13
matrix with actual restricted-role PostgreSQL, all static/docs/type/factor/resource
checks, full frontend build/unit/both browser gates, byte-identical generated API
contracts, prior plus new installed-wheel checks, exact-tree patch/bundle
reconstruction and artifact source-byte verification. Consult the delivery report/
evidence for actual observed counts, warnings and outcomes. Raw run logs/JUnit/
JSON evidence remain ignored/external; intentional synthetic references are source.

Remaining Step 13 work is still independently gated:

1. Provider importers: explicit native owners, CLI/scripts/resource/test consumers,
   genuine input/output references and actual old provider-entry deletion.
2. Thin CLI/public-facade/entrypoint consumer closure, including root transitive
   dataset feedback; finish native Service and identity/supplier effect/helper/
   adapter ownership without moving a monolith into another ambiguous package.
3. Actually delete remaining root/classification/PCAF/reporting/API/schema/db/RLS/
   Settings/protection/constructor/router/error/store compatibility paths after
   their consumers migrate, with source/wheel negative import guards and deliberate
   public import/pickle guidance. No permanent shims are authorized.

Step 14 frontend ownership and Step 15 actual mixed-test/harness/lifecycle closure
remain mandatory. No push/hosted CI/Docker/deployment/live SMTP/antivirus/new live
Arelle execution is implied by local checks. Step 13 must not be marked complete
while any required deletion or owner/consumer closure remains.
