# Classification pipeline — COMPLETE (ADR-001 step 5c)

Baseline `8175845`. Canonical orchestration now lives in
`classify/application/classify_ledger.py`. The existing direct functions, mutable
PipelineConfig and UNCLASSIFIED value move together; no second policy or use-case
wrapper. The old pipeline module is exact aliases, and the public facade/API/CLI
use canonical functions. Genuine old config pickle lookup works.

One **consumer-owned Classifier Protocol** exposes the single operation actually
used: `classify(Sequence[LedgerLine]) -> dict[str, Classification]`. The application
no longer imports the concrete LLM classifier or SDK/file/framework code. RuleSet
and SupplierMemory stay direct concrete in-memory policies: no extra interfaces.
The `llm` argument name/default/position remain compatible; its annotation now
admits the structural classifier instead of only the concrete provider. Usage
and SDK client details are not forced into this application contract.

Entire pipeline AST is unchanged excluding docs/imports/exports and this type
annotation. API/CLI bodies change direct imports/calls only. **390 original test
functions** are unchanged; **130 protected files** remain byte-identical.

Captured before edits: **17 complete orchestration cases**, ordered provider
calls, result/input/fallback identities, summaries, **900 status combinations** and
an original PipelineConfig pickle. A typed non-provider fake independently verifies
pending behavior and absolute-spend share. Three fresh-process import orders pass.

Existing keyed duplicate-ID behavior, shared mutable UNCLASSIFIED value, provider
exception propagation and direct response-dictionary merge are preserved. The
pipeline trusts its provider; it does not gain a new response validator, retry
policy or security boundary. Normal provider precedence remains rules, memory,
then undecided inputs only. These caveats are regression cases, not new features.

## Gate before adapter work

**1,445 normal backend tests passed**, including **8 real restricted-role PostgreSQL
cases**, no failures/errors/skips. Strict mypy **165 files**, Ruff/format/Google docs,
factor integrity (6 datasets / 9,363 factors), byte-identical fresh OpenAPI/types,
Prettier/TypeScript/build, **13 Angular**, **27 public browser**, **5 workspace browser**
checks passed. Built-wheel imports and all pipeline captures pass.

Evidence: evidence/pipeline/ (local artifact: `evidence/pipeline/`; see [evidence policy](EVIDENCE_POLICY.md)). This checkpoint passed and was
committed before 5d provider/ledger changes. No live-model calls, methods/standards
expansion, immutable snapshots, hosted CI or deployment. Demo port 8000 untouched.


## Subsequent adapter checkpoint

Step 5d has completed separately: [ADAPTERS.md](ADAPTERS.md). Its final gate passed
1,487 normal backend cases and all frontend checks. The pipeline/application bytes
above remain unchanged; classification 5a–5d is now complete.
