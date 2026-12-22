# Deterministic classification — COMPLETE (ADR-001 step 5a)

Baseline `5826ac1` (energy complete). User authorized a larger increment: accounting
energy 4d and classification 5a, with full gates and a commit between checkpoints.
No standards/methodology expansion is bundled with either migration.

## Ownership and small runtime design

| Original location | Canonical owner / role |
|---|---|
| `classify/models.py` | `classify/domain/models.py`: three models and three enums |
| `classify/rules.py`: Rule / matching / list composition | `classify/domain/rules.py`: Rule and direct RuleSet |
| Rule CSV parsing/file reads | `infrastructure/files/classification_rules.py`: read_rule_rows / load_rule_csv |
| Bundled exclusions | `infrastructure/datasets/classification_rules.py`: load_default_rules |
| Old models module | Exact aliases; no duplicate model definitions |
| Old rules module | Exact Rule alias and temporary loading-capable RuleSet subclass |

**No new Protocols, repositories, use-case/service wrappers, duplicate DTOs or shared
modules.** Four existing RuleSet operations remain direct: construction, length,
concatenation and first-match lookup. Parsing returns compiled rules, not a second
rule engine. The domain never reads CSV/files/resources or imports the LLM,
workflow, review, memory, infrastructure or framework modules.

Pipeline and other internal classification consumers import canonical values/rules.
API and CLI directly compose `load_default_rules()` and `load_rule_csv()` results.
The classification facade retains its existing public export list and loading-capable
RuleSet. It does not grow a new façade layer around deterministic matching.

## Compatibility and explicit metadata exception

- Rule and all six model/enum names have exact canonical aliases at old modules.
  Public classification model identities remain exact aliases as well.
- RuleSet's original constructor signature matches the canonical and compatibility
  constructors. Match/length/initialization are inherited policy; addition delegates
  to canonical concatenation and wraps the result only to retain the historical
  loading-capable return type, just as the earlier factor facade does.
- Public `default()` / `from_csv()` remain available, as does private `_parse()` for
  historical internal callers. Loader convenience methods now call the explicit
  adapters; third-party overrides of the old private parser hook are not guaranteed.
  The addition override accepts the canonical set type in its annotation.
- The original mutable Pydantic records and mutable rule list stay mutable. Rule
  remains a frozen dataclass; each classification() call returns a fresh suggestion.
- Eight genuine original pickle types load: LedgerLine, Classification,
  ClassifiedLine, Decision, Source, Status, Rule, RuleSet. New values use canonical
  module paths; public loading-capable RuleSet remains at its original path.
- Five newly documented Python classes add **description-only metadata** to
  `model_json_schema()`. Tests assert each added description equals its class
  docstring, then compare the entire remaining structure with the untouched original
  schema capture. Fields, types, defaults, enums, validation and serialized values
  do not change. No special schema hooks/configuration were added just to suppress
  documentation. **Actual exported OpenAPI/generated TypeScript are byte-identical**:
  these model-generated descriptions are not exposed in the current API schema.

## Preserved behavior and evidence

Before classification edits captured three original schemas, all three enums, six
model acceptance/error/prompt cases, 14 rule CSV cases, default/combined rule
matches, every decision/status of the 40-line sample ledger and its summary, and
eight genuine historical pickle types. Errors retain original origin labels,
comment filtering, row counting and regex diagnostics. First matching rule wins;
confidence, provenance and rationale text remain identical.

These captures prove compatibility, not independent correctness. New direct unit
expectations additionally verify field-scoped/case-insensitive matching, any-field
selection, concatenation order, original rule references, frozen rules, fresh
classification values, unmutated source amounts, and prompt-field boundaries with
no file/resource access. All preexisting fake-client workflow tests still execute;
no live-model API call, customer data transfer or classification-accuracy expansion.

Preservation manifest (local artifact: `evidence/classification/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)): complete model
AST, Rule class and four pure RuleSet methods are identical excluding imports/docs/
exports. CSV parser body is identical except returning the ordered list instead
of constructing cls. Nine caller modules change imports only, except API/CLI
replace legacy rule constructors/loaders with the same direct composition. All
**362 pre-existing test functions** remain unchanged; **114 protected files**,
including completed accounting, frontend, examples, factor/shared policies,
reference fixtures and default_rules.csv, remain byte-identical.

A fresh-interpreter check found an import-order cycle through the eager legacy
classification package facade. The in-progress gate was stopped; compatibility
loader imports were deferred until invocation, without adding a new layer or a
second parser. Five fresh-process import tests now cover each new boundary as the
**first imported module**; the same cold-import tests pass against the built wheel.
The full gate was restarted on the corrected final source. Module-level domain
purity does not mean the legacy package initializer is fully decoupled; its broader
workflow imports remain staged work.

## Verification

| Gate | Final result |
|---|---|
| Ruff / format / public Google docs and annotations | Passed |
| Strict `mypy src tests` | **149 files, passed** |
| Normal single-process pytest | **1,228 passed in 72.01 s; no failures/errors/skips** |
| Actual restricted-role PostgreSQL tests | **8 passed**, included above |
| Fresh OpenAPI / generated TypeScript | **Byte-identical** |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular unit tests | **13 passed** |
| Public desktop/mobile Playwright | **27 passed** |
| Authenticated workspace Playwright | **5 passed** |
| Factor manifest | **6 datasets / 9,363 factors, passed** |
| Built-wheel / five cold import orders / original contracts | Passed |

The isolated wheel smoke imports nine modules from the built wheel, verifies five
cold import orders, replays all model/rule/CSV/sample-ledger/pickle contracts, and
rechecks all 118 energy snapshots plus 18 downstream report fingerprint sets from
the final wheel. Raw logs/JUnit and verification JSON are under
evidence/classification/ (local artifact: `evidence/classification/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completion boundary

**Step 5a complete. The next checkpoint is 5b: memory/review policy boundaries.**

Memory/review policy and file separation (5b), pipeline/real consumer ports (5c),
AI/provider and remaining file adapters (5d) remain pending. No new model provider
or customer-data handling capability was introduced. Review and human approval
requirements remain intact. Public compatibility shims remain intentionally.

This increment does not implement organization-wide immutable evidence lineage,
reporting-version/transitional/taxonomy/mapping controls or expanded accounting
methods. PCAF stays 7 of 10; XBRL remains the supported 2024 Set 1 partial export
(35 mappings, 20 numeric concepts, formulas disabled, `filing_compliant=false`).
No assurance, filing compliance, revised-taxonomy support or production-readiness
claim. Hosted CI, external Arelle, Docker and deployment were not run. The genuine
live demo on port 8000 was not modified or restarted.


## Subsequent memory/review/evaluation checkpoint

Step 5b has now completed separately: [REVIEW.md](REVIEW.md). Its final normal
session passed **1,412 tests**, including 8 actual PostgreSQL cases. Earlier 5a-only
results and pending descriptions above are historical; 5c–5d remain pending.
