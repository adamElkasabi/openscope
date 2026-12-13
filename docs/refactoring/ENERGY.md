# Accounting energy — COMPLETE (ADR-001 step 4d)

Baseline `dfe5680`. Canonical policy is now `accounting/domain/energy.py`;
`openscope.energy` exposes exact aliases for GridMix, EnergyMix, all three mix-basis
constants, energy_mix and biogenic_t. All four production consumers import the
canonical definitions. No wrappers, ports, repositories or shared modules added.

## Preserved policy and compatibility

The entire original module AST is identical excluding imports, documentation and
explicit exports. Public callable signatures/defaults remain identical. All original
GridMix/EnergyMix pickle bytes load and new canonical round trips pass. New pickle
module paths change to accounting; backward readability by old releases is not promised.
Models remain mutable; GridMix retains its existing validation/tolerance rather than
silently introducing new validation or immutability requirements.

Physical purchased electricity and heat are independently selected per site: LB
presence takes priority, with MB-only fallback. Certificates remain consumption-
capped. Residual, stated, then grid mix precedence is unchanged. Missing source or
content still **withholds complete source totals**, not merely warns. Known subtotals
are not misrepresented as complete E1-5 facts. Biogenic amounts remain outside
scoped totals, and Scope 2 biogenic reporting still excludes market-only rows.
This is site-level selection, not proof of matching meters/periods or contracts.

Captured before edits: **118 full energy snapshots** (18 selected plus 100 seeded),
including every dataclass field/completeness property and each scope's biogenic
amount. The 18 selected cases additionally pin complete JSON/CSV/Markdown report
hashes with current/prior/base periods. These are compatibility captures, not
independent accounting references. New hand-calculated tests separately verify
consumption, certificate cap, mix precedence, null-vs-zero withholding and no-I/O
aggregation. Existing heat, completeness, actual-XBRL-byte and accounting references
remain unchanged and pass.

## Full gate before classification work

- **1,177 normal-session backend tests passed**, including **8 real restricted-role
  PostgreSQL tests**, zero failures/errors/skips.
- Ruff, formatting, Google docs/annotation gates; strict `mypy src tests` **141 files**.
- Fresh OpenAPI/generated TypeScript byte-identical; Prettier/TypeScript/build pass.
- **13 Angular**, **27 public**, **5 authenticated browser** tests pass.
- Built-wheel smoke: canonical/caller/legacy identities, 118 snapshots,
  18 downstream fingerprint sets and two genuine old pickle types pass.
- Preservation: **354 pre-existing test functions** retained except adding energy.py
  to the explicit domain inventory; **119 protected files** byte-identical.
- Factor manifest: **6 datasets / 9,363 factors** verified.

Logs/JUnit/hashes: evidence/energy/ (local artifact: `evidence/energy/`; see [evidence policy](EVIDENCE_POLICY.md)).

**Accounting steps 4a–4d are complete.** In the same user-authorized larger increment,
classification step 5a follows only after this checkpoint passed. No standards or
coverage expansion, immutable evidence-lineage model, hosted CI or deployment is
claimed. The genuine demo on port 8000 is untouched.
