# Supplier 10c — concrete evidence/scanner adapters and evidence workflows

This independently gated extraction follows accepted 10b commit
`3f580ee38da38d85e9b9615852abf3c3d1a60fa4`. It adds no feature, accounting method,
coverage/profile, schema, scanner download or runtime dependency requirement.

## Ownership after this gate

| Concern | Owner |
|---|---|
| Filename/type/content validation; authenticated evidence byte decryption and integrity checks | `infrastructure/files/supplier_evidence.py` |
| Scanner executable validation, exclusive private temporary file and ClamAV-compatible invocation | `infrastructure/files/supplier_scanner.py` |
| Upload/withdraw, historical-reference/quota checks, clean-download guard and owner file-list orchestration | `suppliers/application/evidence.py` |
| Consumed stream/mutable evidence/quota/byte-operation views | `suppliers/application/evidence_ports.py` |
| Existing configured Fernet implementation | `infrastructure/security/identity_secrets.py` — reused from 9c, not duplicated |
| Existing concrete SMTP/TLS/auth/message delivery | `infrastructure/mail/smtp.py` — reused from 9c, not duplicated |
| Invitation staging/cancellation orchestration | `suppliers/application/requests.py` — unchanged from 10b |
| Borrowed-session evidence queries/constructors | Temporary extension of `api/supplier_store.py`; canonical persistence is Step 11 |
| Live byte/configuration callbacks | Temporary extension of `api/supplier_composition.py`; final composition is Step 12 |
| HTTP/multipart/body-limit/security capability binding and response headers | Existing API owners; final transport is Step 12 |
| Scanner row selection/leases/versioning/scan audit commits | Existing worker in `api/supplier_evidence.py`, pending canonical persistence |
| Outbox SQL/CAS claims/retries/erasure/supplier-event persistence | Existing worker in `api/identity_security.py`, unchanged; pending canonical persistence |

**Outbox does not need a second SMTP adapter.** The concrete implementation was
already extracted at 9c and is shared by identity and supplier invitations. Its
entire source and SQL worker remain byte-identical in 10c, with original supplier
success/failure/rotation contracts still executed. Reusing it closes the concrete
mail concern of this gate; it does not pretend the worker's SQL ownership is final.

Native byte/scanner modules import no API, FastAPI, SQLAlchemy, concrete Service or
runtime Settings. Evidence application code imports no concrete file, process,
crypto, transport or persistence implementation. It consumes the same live
configuration and same mutable caller transaction, never a second session or a
transaction that auto-commits on return.

## Exact ordering and fail-closed behavior

### Upload and withdrawal

Upload still checks editability and private authenticated deployment **before**
reading bytes. Its structural Upload port is a lazy bounded byte stream, not an
HTTP request/DTO; the existing UploadFile satisfies it without copying the body.
The async read remains at its original point and uses current `FILE_LIMIT + 1`.
Filename/content-type defaults are read after the byte read, not eagerly before it.
Validation precedes encryption; encryption precedes request/tenant quota reads.
Existing quota creation, quota increment, token generation, digest, evidence add,
event/version/flush, explicit commit and post-commit projection retain their order.
No early flush, independent quota reservation or schema/isolation change is added.

Withdrawal still checks editability and ownership, iterates original submission
history **before** the already-withdrawn guard, then reads/decrements any quota,
erases the working evidence ciphertext, appends the event, commits and projects.
Evidence referenced by any historical submission remains retained. Audit rows are
not overwritten or removed. Unknown runtime/SQL/stream exceptions still propagate.

Owner file listing keeps its original **creation-order** SQL. It deliberately does
not reuse the portal's existing unordered evidence query. Inverse expansion caught
that distinction during implementation; it was restored before the final matrix,
and an independent multi-file test now locks down the ordering.

### Byte adapter

The existing PDF/text-only rules, UTF-8 BOM support, filename/control-character
rejections, PDF header/end-marker checks, active-markup/binary rejection and size
limits are retained. The API validation wrapper passes its live file-limit value.
Native failures use SupplierFailure categories; the interface maps existing
413/415/422/409/503 statuses/details. Unexpected encoding/callback failures are not
broadly relabelled. The new TOO_LARGE/UNSUPPORTED categories do not change DTOs or
HTTP contracts.

Decryption still uses the live configured cipher callback. Only InvalidToken gets
the existing unavailable detail; size mismatch or SHA-256 mismatch gets the existing
integrity conflict. Download checks scanned-clean status before decryption, returns
only verified bytes, and retains exact content type, UTF-8 attachment disposition,
no-store, nosniff and sandbox response headers.

### Scanner adapter and worker fence

The current absolute executable/file/X_OK validation still happens **before** worker
queries/claims. The worker's existing SQL/status/expiry/attempt guards, five-minute
lease, row-version behavior, first claim commit, decrypt point, final status/audit
commit and counters are unchanged. No concurrency algorithm is silently replaced.

The concrete adapter preserves the temporary-directory prefix, random 16-byte hex
filename with original suffix, O_WRONLY|O_CREAT|O_EXCL and mode 0600, byte write,
argument vector `[scanner, --no-summary, --, private-path]`, no shell, DEVNULL for all
three process streams, 45-second timeout and check=False. Exit 0 is clean, exit 1 is
rejected, everything else is scan_error. Private plaintext is cleaned on normal and
exceptional exits. No remote evidence URL is fetched and no process output/body is
logged.

OSError, subprocess.TimeoutExpired and translated decryption HTTP failures remain
caught at the original worker boundary; content stays unavailable. Unknown runtime
failures retain their original propagation/lease behavior. A scan result is not
independent assurance of the document or its accounting claims.

## Temporary compatibility is not permanent ownership

Narrow API wrappers retain the existing helper signatures and HTTP mapping. The
composition bridge resolves the actual live legacy module, rather than freezing
settings/limits/helper functions at startup. Existing cipher, entropy, digest,
validation, event, projection and subprocess/module patch seams remain live. Shared
os/tempfile/secrets/subprocess modules are explicit compatibility aliases where
consumed, not new implementations.

Remaining capability auth/throttling/tenant binding, response construction, body
limiting and SQL workers are deliberately not moved wholesale here. Step 11 must
move canonical persistence; Step 12 must finish transport/composition. Step 13 must
migrate consumers and **actually delete** superseded bridges, aliases and legacy
entry modules/root compatibility shims. None is a permanent exception.

## Failure and verification references

Before production edits, all three Python versions captured **31 byte-validation
cases and 16 complete evidence workflows (94 HTTP responses)**, including scanner
invocation/private-file observations and persisted request/evidence/quota/events.
Five helper signatures and original limits are frozen too. Only generated audit
dates/private temporary paths/random authenticated ciphertext are normalized or
made opaque; content/digests, scan state, quota/version/lease values, headers,
filenames and status/details remain checked. Synthetic scanner results are not a
real antivirus certification. Existing tests additionally execute a synthetic
ClamAV-compatible executable.

Intentional fixture:
`tests/integration/contracts/fixtures/supplier-adapters-before.json.gz`.
Decompressed SHA-256:
`a51f3e8a09937c061ab918939983cdfb57abb61940ececc88b47f7ce79202b1d`.

All 53 new frozen checks also pass against independently reconstructed pristine
10b production on each interpreter. Earlier 10a/10b/identity frozen references
remain unchanged and executed. Independent native byte/application tests cover
cross-port effect order, early failures, private-file cleanup, error identity,
integrity and live executable permissions. Architecture checks enforce inward/cold
imports, consumed operations and delegation rather than copied mechanics.

Real-session upload/withdraw event/commit failure tests verify atomic rollback of
ciphertext/quota/event/request-version changes; post-commit projection failure
intentionally leaves committed data durable. Existing real PostgreSQL isolation,
concurrency and append-only-history tests remain unchanged and run in the full
matrix. Native tests do not claim to replace these integration gates.

Seven original evidence/mail test functions (15 parametrized cases) moved unchanged
from the flat supplier file into
`tests/integration/suppliers/test_supplier_evidence_http.py`. Original test bodies,
decorators, assertions and fixture cleanup were preserved, not rewritten. Remaining
flat runtime/backfill tests still require their owning migrations and Step 15.

See the delivery report/evidence archive for executed results. Raw logs/JUnit/JSON
are not tracked source; they stay in ignored verification storage or delivery/CI
artifacts. Hosted CI, push, deployment, Docker, live SMTP, real antivirus
certification and live Arelle execution are not claimed by local tests.

**Next: separately gated Step 11 — canonical persistence ownership**, followed by
Step 12 API/composition closure, Step 13 actual compatibility deletion, frontend
ownership and Step 15 mixed-test/harness closure.
