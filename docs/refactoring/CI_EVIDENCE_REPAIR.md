# CI repair against the exact failing 7b delivery

Failing run: <https://github.com/adamElkasabi/openscope/actions/runs/49210863958>
Baseline: `d211f0706a2b5f299e7b3668e492b626c13d4dfc` (`pcaf-7b`).

## Verified cause

The delivered workflow enabled the generated-evidence guard while the exact hosted
revision still tracked **152 generated reports / 83,058,596 bytes** rejected by that
guard. Running the exact shell condition against that revision reproduces exit 1.
The dependency-install cancellation was a consequence of Python matrix fail-fast;
the run's annotations identify Python 3.13's failed guard as the initiating failure.
This was an incomplete integration in the delivery, not a dependency-install error
or a reason to weaken the user's evidence policy.

The revision also retained the superseded `src/openscope/pcaf.py` alongside its new
same-name package, `src/openscope/pcaf/`. That file was already replaced by the 7a
versioned package. This repair explicitly carries that pending deletion too; the
new package still exposes the historical v1 facade and preserves old contracts.
It does not prematurely delete other Step 13 compatibility shims.

## Correction

- Remove only the 152 previously identified generated reports from tracked source.
  Raw evidence remains an artifact/local-storage concern, not application source.
  History is not rewritten; prior report contents remain in the baseline commit.
- Remove the superseded same-name module already replaced by the 7a package.
- Keep the evidence guard's complete path selection and manifest exception intact.
  It now prints offending paths and an actionable CI error, and runs immediately
  after checkout, before installing dependencies.
- Add 17 integration regressions executing the actual workflow shell block against
  isolated Git indexes: positive/negative cases, nested reports, spaces in paths,
  authoritative references, local untracked reports, and Git-error failure handling.
  A package-layout regression rejects resurrection of the superseded module.

No canonical financial model, calculator, API/persistence behavior, frontend,
existing test, frozen reference or factor manifest is changed. Beyond removing the
superseded module, runtime sources are byte-identical. Verification checks compare
against this exact hosted baseline, not just the earlier local milestone tree.

## Verification

The exact failing guard was reproduced before repair; after repair the real guard
passes. All 17 new regressions pass as part of normal pytest.

| Gate | Result |
|---|---|
| Python 3.11.18 full normal coverage suite | **2,071 passed**, 128.46 s |
| Python 3.12.16 full normal coverage suite | **2,071 passed**, 127.35 s |
| Python 3.13.18 full normal coverage suite | **2,071 passed**, 129.23 s |
| Failures / errors / skips | **0 / 0 / 0**, each interpreter |
| Real PostgreSQL isolation/security tests | **8 passed**, each interpreter |
| Ruff / formatting / migrated documentation and annotation lint | Passed |
| Strict mypy | **202 source files**, all three interpreters |
| Fresh wheel and frozen PCAF contracts/resources/cold imports | Passed, all three interpreters |
| OpenAPI / generated TypeScript | **Byte-identical** |
| Frontend formatting / types / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Factor manifest | **6 datasets / 9,363 factors**, passed |
| Existing genuine demo | HTTP 200, untouched |

Python 3.13 emitted **82 existing SQLite ResourceWarnings**, without suppression;
3.11 and 3.12 emitted none. No existing tests or references were weakened.
Read-only comparison confirms **364 preexisting files** are byte-identical to the
exact failing commit, excluding the intended removals and workflow change.
Verification explicitly imported the repaired checkout, not the older editable
installation. Raw output stays only in ignored
`.cache/verification/ci-evidence-repair/` or a separate optional evidence archive.

## Delivery requirement

The correction must carry **deletions**, not only replacement/additional files.
A binary-capable repair patch is supplied against the exact failing revision and
must be verified against its tree before delivery. A source ZIP alone is not a
sufficient update mechanism for removing superseded tracked files. No hosted run,
push, deployment or successful rerun is claimed by local verification.

PCAF 7c remains unstarted. Step 13 shim deletion and Step 15 mirrored-test closure
remain mandatory. No new methodology coverage or assurance is introduced.
