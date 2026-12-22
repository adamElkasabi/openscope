# Verification evidence policy

Keep reviewable source, authoritative test references and concise acceptance summaries
in Git. Do not commit raw verification-run output.

## Tracked

- Source code, verification tools and CI configuration.
- Concise Markdown milestone reports with baseline/commit, scope, results and caveats.
- Reviewed correctness references and frozen **test inputs/expected results** in
  `tests/reference/` and `tests/integration/contracts/fixtures/`, including genuine
  pre-move pickle/schema/behavior references. These are test dependencies, not run dumps.
- `docs/audit/factor_manifest.json`: the reviewed factor integrity/provenance baseline
  consumed by `scripts/audit_factors.py --check`. It must not be silently regenerated.
- Bundled methodology/catalog/dataset assets used by the actual application.

## Not tracked

Raw stdout/stderr logs, JUnit XML, coverage output, dependency dumps, probes,
preservation/verification JSON and independent-validator run reports belong in CI
artifacts or an ignored local directory. Use `.cache/verification/<milestone>/` for
new local runs. The historical `docs/refactoring/evidence/`, baseline-repair JSON and
generated audit-report paths are also ignored to avoid accidental recommits.

The Python CI matrix publishes its JUnit output using `actions/upload-artifact`;
stdout remains in the CI run log. Local source archives do not include ignored files.
Separate evidence archives can be supplied when needed without making them source.

Historical reports retain measured outcomes and identify their old local artifact
paths. Those paths are **not files promised by a fresh checkout**. Reproduce using
the verification commands/tools, or obtain the separately supplied evidence archive.
A hash/reference alone is not a claim that a hosted CI job was run or passed.

## Cleanup scope

The cleanup following planning 6b removes **152 generated files / 83,058,596 bytes**
from the tracked tree, including the historical refactoring evidence directories,
baseline-repair dumps and generated audit/XBRL reports. Files remain locally for
reference. No test fixture, test assertion, reviewed factor manifest, methodology
asset or application behavior was removed.

This does not shrink previous Git commits. Rewriting published history would require
a separately approved and coordinated history rewrite; none was performed.

## Guardrails

CI rejects tracked files under `docs/refactoring/evidence/` and the known generated
audit/baseline-report paths (excluding the reviewed factor manifest). `.gitignore`
also blocks these generated-report paths. Do not bypass these protections with
`git add -f` for run output, and do not update frozen fixtures just to match a new run.
The scripts' default run-report destinations are under ignored `.cache/verification/`.
