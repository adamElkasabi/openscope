# Authorized prerequisite fix — SQLite frozen-valuation rollback

Baseline: `e14b00a88e158ded7a1b896975cf74e9f2685ded` (completed 7c).

A new 7d failure-injection test exposed an existing SQLite transaction defect. The
exact old helper was executed independently to reproduce it: after reservation and
rollback there were **zero portfolios but one persisted frozen-valuation lock**.
The user explicitly authorized fixing this in a separate commit before resuming 7d.

## Cause and bounded correction

Python sqlite3's legacy transaction mode does not physically begin a transaction
for the initial SELECT. Releasing the first SAVEPOINT can consequently commit its
reservation even though SQLAlchemy still represents an outer session transaction.
A later failed calculation, failed commit or session close cannot undo that lock.

Immediately before the first frozen-property reservation savepoint, the helper now
checks the actual driver transaction state. On SQLite only, if no physical outer
transaction exists, it issues `BEGIN`. It does not commit, replace the session,
change global engine isolation, begin read-only requests, alter PostgreSQL behavior,
change the savepoint/unique-key comparison algorithm or add schema migrations.

This intentionally corrects **failed-save rollback behavior**; it is not presented
as behavior-preserving refactoring. Successful calculation/snapshot outputs, existing
conflict text, tenant scoping, ledger immutability and financial semantics stay the
same. Three new SQLite rollback assertions failed before the fix and pass after it;
they were not weakened. The original failing 7d regression remains to be resumed.

## Verification before the prerequisite commit

- **619 focused financial/schema/HTTP/transaction tests passed** on each of Python
  3.11.18, 3.12.16 and 3.13.18, with zero failures/errors/skips.
- Included **11 actual PostgreSQL cases per interpreter**: the original eight
  concurrency/security/isolation cases plus three failed-save rollback cases.
- SQLite covers calculation rollback, failure of the outer commit, context-manager
  close, read-only non-reservation, successful freezing and competing first saves.
- Original frozen 7a/7b/7c references and original financial assertions pass unchanged.
- Ruff/format and strict typing pass; no raw evidence is tracked.

Raw before/after output belongs only in ignored
`.cache/verification/pcaf-atomicity/`. This prerequisite's focused results are not a
claim of a separate full-suite/front-end gate: the complete normal supported-version,
frontend/browser, wheel, API byte-comparison and factor gates are required after
resuming 7d, before that milestone is delivered.
