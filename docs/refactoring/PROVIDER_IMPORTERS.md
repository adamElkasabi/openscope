# Step 13b — native provider input owners and actual old-package deletion

**13b is a separately gated Step 13 checkpoint, not completion of Step 13.** It
closes the remaining provider-input implementations after 13a's actual `io.py`
deletion. It does not combine importer cleanup with unverified CLI/facade/Service/
identity/supplier ownership or remaining shim deletion.

## Actual owners and consumed migration

| Removed module | Canonical native owner |
|---|---|
| `openscope.importers.aib` | `openscope.infrastructure.files.factor_importers.aib` |
| `openscope.importers.desnz` | `openscope.infrastructure.files.factor_importers.desnz` |
| `openscope.importers.eea` | `openscope.infrastructure.files.factor_importers.eea` |
| `openscope.importers.useeio` | `openscope.infrastructure.files.factor_importers.useeio` |

**The whole old `src/openscope/importers/` package is deleted**, including its
initializer and all four modules. No replacement shim/package, import hook,
sys.modules registration, permanent alias or forged `__module__` is introduced.
Source and fresh-wheel negative imports verify all five removed module paths.
The new package initializer remains the original docstring only, without eager
workbook loading or an ambiguous global provider registry.

All four actual CLI `import-*` commands use canonical local imports. All six
existing test consumers migrate directly: AIB, DESNZ, EEA, USEEIO, Category 3 and
energy. No command syntax, output, exception handling or old test assertion changes.
README/methodology EEA source links now point to the actual owner; their accounting/
provenance text stays the same. No scripts/examples/packaging/deployment source
contains a positive old provider import; the pre-edit scan found no other executable
consumer. The optional dependency extra **`openscope[importers]` remains valid**:
that installation extra is not a Python module path and is not removed or renamed.

## Behavior retained, including the boundaries and limitations

These modules are native **local-file/provider adapters**, not new accounting
methods or HTTP clients. Their existing provider-specific interpretation belongs
with the external-format boundary; no new generic parser framework/unused port is
introduced. DESNZ's existing 378-line algorithm is not declared a core domain or
copied into multiple layers. Existing factor/domain/shared types remain their
canonical imports. Optional openpyxl stays lazily imported only by workbook reads.

- **AIB:** exact country sorting/duplicate behavior, numeric/NA/percent/comma handling,
  header rules and missing sheets/year precedence. Production/residual factors
  preserve direct-CO2-only meaning, source/licence statements and no invented
  CH4/N2O/upstream/grid-loss coverage. Mix tolerance/normalization/rejection and
  withheld/inconsistent-mix diagnostics remain. Workbook lifetime and load flags
  retain original finally-close behavior.
- **DESNZ:** exact header/year detection, unit/scope/category maps, record grouping,
  duplicate-gas and unknown-row/unit behavior, AR5 gas reconstruction/reconciliation
  fallback, AR4 bioenergy basis, energy and biogenic matching, Category 3 upstream
  links and ambiguity handling. No new unit, numerical method or source coverage.
- **EEA:** exact markup/country aliases/unknown diagnostics, year ordering/cutoff,
  value parsing/missing/negative handling, latest-year early-estimate notes, AR5/
  generation-based location factors and original local JSON/OSError wrapping.
  No hidden network fetch, broader country list or reporting-year inference.
- **USEEIO:** original margins/purchaser-price basis, gas aliases/CO2E pseudo-gas,
  methane interpretation, commodity sorting/aggregation, absolute/relative
  reconciliation and published-total fallback, unknown-gas handling, USD/year and
  original notes. No new EPA dataset version or support inferred from a source move.
- No source dataset assets, factors, manifests, templates, DB/schema, stored
  snapshots, generated API types or frontend files change. Existing quirks such
  as unwrapped missing workbook/CSV errors remain, not silently harmonized with
  EEA's explicit read-error wrapper. No validation/rounding/error-policy hardening
  is hidden in a behavior-preserving deletion checkpoint.

## Strict docs/typing without runtime workarounds

The existing full infrastructure D/ANN gate now covers all four owners. Missing
public report/parser/reader summaries were added without changing signatures or
error text. Four private scalar annotations refine `Any` to `object`; the private
DESNZ year-reader accepts a minimal structural `_YearWorkbook`/`_YearSheet` pair
for the **two operations actually consumed**, replacing its unbounded `Any`.
These are type-only protocols with ellipsis methods, not runtime wrappers or
new workbook owners. Bodies, constants, comparisons and session/file operations
remain identical; no ignore, broad `Any` workaround or gate exemption is added.

## Genuine pre-edit references and audit

Source-pristine accepted 13a `9057a6e93183687355549ef1a039c3ebcdca8f51` supplied
**111 cases** independently on Python 3.11.18, 3.12.16 and 3.13.18. Raw captures
are byte-identical after narrowly documented temp-root/set-repr normalization;
combined fixture decompressed SHA-256 is
`b0da1c09642baa870a11cd9f4c6f0e85867bf190af9ad49b1832f25f2385b929`.
See the fixture's adjacent provenance for raw hash, scenario counts, precise bounds
and the pre-edit DESNZ parse-error probe correction. Never regenerate expected
outputs from moved production. Every interpreter passed the final 111 tests before
edits and passes independent pristine-archive references too.

**30 architecture/deletion/cold/negative/consumer/default/pickle checks** accompany
those cases: **141 new checks total**. Cold owners cannot import API/CLI/HTTP/SQL/
network libraries or optional openpyxl or read application data at import time.
Installed dependency metadata discovery is explicitly allowed, not application
file I/O. Domain/application boundaries are not weakened.

The independent audit compares **each complete original provider module AST**,
including all functions, constants/maps/thresholds/defaults/field ordering and
file/error/close/parse/link sequences. It allows only documentation summaries and
the five exact private annotation refinements/two structural contracts above.
Each of seven existing consumer files is compared after only exact owner-import
translation and contiguous-import sorting: every implementation/test/assertion
remains. README/methodology only change their EEA source path. **635 other baseline
files are byte-identical.** No prior frozen fixture or behavioral expectation changes.

## Deliberate import and pickle break

Replace downstream imports explicitly:

```python
from openscope.infrastructure.files.factor_importers import aib, desnz, eea, useeio
from openscope.infrastructure.files.factor_importers.desnz import link_cat3
```

`import openscope.importers` and every old child-module import now deliberately
raise `ModuleNotFoundError`. Do not restore a compatibility directory to hide the
break. Old function/report-class/report-instance pickles that refer to these
modules deliberately fail as well. Rebind trusted callable registries/recreate
trusted report objects at their new owner. No generic pickle remapper, automatic
unpickling of customer data or falsified class metadata is supplied; **never
unpickle untrusted input**. Native callable/report-class pickles retain real
ownership and native report instances still round-trip.

Provider source XLSX/JSON/CSV and factor CSV documents are data, not callable/report
pickles. Their bytes/interpretation and accounting/PCAF/supplier stored snapshots
are not migrated or reinterpreted. This remains a development checkpoint at the
existing version 0.15.0, not publication of a backwards-compatible release. Final
Step 13 release/version guidance must consolidate all deliberate import-path breaks.

## Gates and work still required

Acceptance retains complete single-process supported-Python suites with real
restricted-role PostgreSQL, all static/docs/type/factor/resource checks, frontend
format/types/unit/build/both browser projects, byte-identical generated OpenAPI/
TypeScript, prior plus provider installed-wheel references/cold/deletion/pickles,
and exact-tree source/patch/bundle reconstruction. Observed counts/warnings/failed
preliminary attempts belong to the external report/evidence. Raw logs/JUnit/result
dumps/scripts remain ignored/external; frozen synthetic references are source.

**Step 13 remains in progress.** Next: independently gated thin CLI/public-facade/
entrypoint/root dataset-import closure, and finish Service/identity/supplier/
context/store/security/effect/helper/adapter ownership and consumer migration,
without moving a monolith to a new ambiguous package. Then actually delete all
remaining required root/classification/PCAF/reporting/API/schema/db/RLS/Settings/
protection/constructor/router/error/store compatibility entries, with negative
source/wheel guards and explicit migration guidance. Temporary shims cannot remain
permanent. Existing mixed flat tests retain their assertions until Step 15's
real ownership/harness/lifecycle closure; Step 14 frontend ownership remains.
No push, hosted CI, deployment, Docker, live provider certification, real SMTP/
antivirus or new live Arelle execution is claimed by local verification.
