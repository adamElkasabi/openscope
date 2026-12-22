# Supplier engagement — fork v0.14.0

This milestone adds private supplier evidence collection, controlled uploads, explicit invitation delivery, append-only review history, and previewed, reversible inventory incorporation. Acceptance **never** automatically changes an inventory. This remains an alpha deployment, not independent assurance, a product-carbon-footprint engine, or a claim of filing compliance.

## Operator prerequisites

Follow [identity deployment](IDENTITY_DEPLOYMENT.md) first: private HTTPS deployment, closed registration, provisioned administrators, MFA, verified email policy, a stable `OPENSCOPE_SECURITY_KEY`, backups, and a separate PostgreSQL migration owner/runtime role. SQLite supports local testing but does not provide PostgreSQL's raw-SQL RLS or append-only policies. Do not expose an owner/superuser connection through the service.

Back up the database and security key before migration. Stop ordinary writers while migrating. Use the migration-owner URL for:

```sh
python -m openscope.interfaces.cli.manage migrate
```

Then switch back to the non-owner, NOBYPASSRLS runtime URL. Grant the runtime role SELECT/INSERT/UPDATE/DELETE on the new tables and USAGE/SELECT on their sequences as described in the identity deployment guide. The API verifies RLS at startup. New tenant tables are `supplier_events`, `supplier_evidence`, `supplier_quotas`, `supplier_inventory_states`, and `supplier_inventory_links`.

The migration is additive. Existing surviving supplier submissions/reviews are transcribed once with actor `legacy-import`; it does **not** reconstruct overwritten past revisions. Legacy submissions without explicit periods, reported GWP basis and attached clean evidence cannot be incorporated. Retain the pre-migration backup for recovery; this release has no destructive down-migration.

### Evidence scanning

Install a maintained ClamAV scanner and current signatures separately. Configure an **absolute executable path**:

```sh
export OPENSCOPE_EVIDENCE_SCANNER=/usr/bin/clamscan
python -m openscope.interfaces.cli.manage scan-evidence --tenant YOUR_WORKSPACE_ID --maximum 20
```

Run this worker on a schedule for each provisioned workspace, using its trusted operator-known ID. The service does not enumerate customers publicly or run an automatic background scheduler. The executable receives `--no-summary -- PATH`; exit 0 means clean, 1 rejected, all other exit codes/errors/timeouts remain unavailable. No shell invocation, stdout/stderr capture, supplier filename in scanner argv, or document logging. Each file gets at most three scan attempts, a five-minute claim lease and a 45-second process timeout. Scan errors can be retried by running the worker again; after three failures, investigate the scanner and ask for a new upload. There is no API override to mark a document clean.

Plaintext exists briefly in a mode-0600 random file in a private temporary directory. Use an encrypted ephemeral filesystem, least-privilege scanner account, OS resource controls and monitoring. Quarantine, scanner signatures, and malware detection must be independently tested in the actual deployment. Tests use a deterministic fake scanner, **not** real antivirus certification. No CDR, PDF semantic validation, or guarantee against malicious documents is provided. Users must keep local document readers patched; files download as attachments, never embedded previews.

### Invitation email

Configure `OPENSCOPE_PUBLIC_URL` to the real HTTPS origin and set `OPENSCOPE_SMTP_HOST`, `OPENSCOPE_SMTP_PORT`, `OPENSCOPE_MAIL_FROM`, and any SMTP credentials in a secret manager. STARTTLS is enabled by default. The existing encrypted identity-mail outbox is reused:

```sh
python -m openscope.interfaces.cli.manage deliver-mail
```

Schedule the worker; creating a request only **queues** email. The UI distinguishes manual, queued, retrying, failed, expired/cancelled and delivered states. Retry is bounded to five attempts; failed attempts have a 60-second delay. A worker success means SMTP accepted the message, not that a mailbox received/read it. SMTP can be at-least-once after a crash. Delivery success/failure events retain mail ID and attempt, never the capability/body. No production email was sent during verification.

## End-to-end workflow

1. **Buyer → Suppliers:** create a named, year-specific invitation. Select manual private link or queued email. Copy the private link once. Default validity is 30 days, configurable 1–90 days. Email delivery requires the private authenticated deployment and mail settings. Manual invitations send no email.
2. **Supplier:** open the capability link; no buyer account is required. The browser removes its fragment from the address bar and keeps the capability only in component memory, not local/session storage. After a full reload reopen the original private link. Do not forward it. The capability is stored hashed server-side and resolves exactly one request/workspace. Revocation/expiry immediately block subsequent access.
3. Upload PDF or UTF-8 text. Uploads appear as **quarantined**. Ask the operator to run the scan worker, then use **Refresh scan status**. Only clean documents can be attached to a submission or downloaded. Select the clean documents to attach.
4. Submit gross annual Scope 1, location-based Scope 2, optional market-based Scope 2/Scope 3, methodology, organizational boundary, exact calendar-year start/end, reported AR5/AR6 GWP basis and contact. Optional blanks mean missing, not zero. The external-assurance checkbox is a supplier claim, not a verified quality upgrade. External HTTPS evidence URLs are inert references: the server never fetches them.
5. Buyer inspects **Evidence & history** and records a review note: accept or request changes. The modern review identifies the displayed submission ID and request version; stale reviews fail with 409. Requesting changes allows a new immutable revision. Prior submissions/reviews remain in history. Authenticated buyer identity supplies the reviewer, not a user-entered name.
6. On an accepted revision, choose **Prepare inventory allocation**. The current alpha UI uses editable, validated JSON with available inventory IDs rather than a multi-step allocation wizard. Fill in share, allocation basis, goods boundary, upstream treatment, category 1 or 2, chosen Scope 2 basis, Scope 3 inclusion, exact replacement activity IDs and approval note.
7. **Preview inventory change** first. Check allocated/replaced/delta totals and warnings. Apply binds the identical input, current submission/request version, evidence and inventory-lineage state. Any change requires another preview. Apply creates a **new inventory ID**; select that snapshot in Overview/Disclosure. It does not silently switch every existing report to the new ID.
8. **Reverse** an active incorporation by supplying the current lineage-head inventory ID, incorporation event ID and reason. Apply/reverse responses report the new ID. A reversal restores replaced estimates into another snapshot; all previous inventories and audit events remain. For an older incorporation, find its event in history and update the input to the current head. Stale heads, duplicate incorporation and duplicate reversal are rejected.

**Rotate link & queue email** invalidates the old capability and cancels queued old mail. The delivery API also supports rotation to a new manual link. Revoked requests cannot be revived; create a new request. Cancellation cannot recall a message already in SMTP flight, but its old capability remains invalid. Once submitted, data is locked pending review; accepted data cannot be edited by the supplier. To correct accepted data, reverse any active inventory use, revoke the old request and issue a fresh request. This release does not edit approved historical revisions in place.

## Upload limits and confidentiality

| Control | Enforced behavior |
|---|---|
| File | 1 byte–5 MiB; PDF signature/end marker + MIME + extension, or printable UTF-8 text |
| Multipart body | Bounded before parsing: 5 MiB + 64 KiB overhead, including chunked bodies |
| Request quota | 10 retained non-withdrawn files, 25 MiB |
| Workspace quota | 100 MiB retained plaintext-equivalent bytes, atomically versioned |
| Naming | Simple bounded filename; no paths, control/Windows-reserved characters; random storage ID |
| Storage | Fernet-authenticated ciphertext in database, SHA-256 and byte count checked before use |
| Download | Clean-only authenticated buyer or matching supplier capability; attachment, no-store, nosniff, sandbox CSP |
| Withdrawal | Editable request only; cannot withdraw any historical submitted evidence; otherwise ciphertext erased and quota released, metadata/event retained |
| Rate limit | Shared database-backed IP/capability windows; invalid/expired/revoked links fail closed |

Rejected or scan-error uploads consume quota until eligible withdrawal. Submitted evidence stays retained even if a later revision omits it. There is no general document-deletion API, retention scheduler, encryption-key rotation UI, bulk object storage or cross-workspace sharing in this milestone. Define retention, legal erasure, backup deletion and key escrow processes before collecting real customer data. Encryption does not hide plaintext from a trusted application process holding the key, nor does RLS defend against a database administrator or stolen migration credentials. Global capability/outbox/identity resolver tables are trusted application infrastructure, not anonymously queryable data APIs.

## Accounting boundary and deliberate limitations

The only incorporation equation is:

`allocated tCO2e = (supplier Scope 1 + selected Scope 2 + optionally supplier Scope 3) × buyer share`

Example: `(100 + 20) × 0.10 = 12 tCO2e`. With market Scope 2 = 10 and included supplier Scope 3 = 500: `(100 + 10 + 500) × 0.10 = 61 tCO2e`. Location and market Scope 2 are never added together. Shares must be >0 and ≤1. No offsets, avoided emissions, FX conversion, inferred proration or silent aggregate GWP rebasing are performed. Reporting year/full calendar-year period and supplier/inventory AR5/AR6 basis must match. A current accepted revision with at least one attached clean document is mandatory.

This is an explicitly approved **company-level allocated estimate**, recorded with calculation method `estimated`, custom provenance and fixed conservative application quality score 3. It is **not** the GHG Protocol's product-level supplier-specific method, a completed hybrid cradle-to-gate calculation, a PCAF data-quality grade, or independently assured primary data. The GHG Protocol's category 1 guidance distinguishes product cradle-to-gate data from supplier Scope 1/2 allocation plus upstream gap-filling. This workflow does not fill those upstream gaps automatically. The reviewer must reconcile product mix, economic/physical allocation suitability, upstream coverage and overlapping supplier Scope 3 before using the estimate for disclosure.

Replacement is explicit and limited to matching supplier + Scope 3 category 1/2. Appending can double count other spend/activity estimates; the preview warns rather than pretending to find all overlaps. A lineage blocks repeated use of the **same request**, not semantic duplicates created under new requests, name variants or unrelated inventories. No automatic global deduplication or total-across-customers allocation check is claimed. One allocation per request/lineage is supported; split-category allocations require separately reviewed requests and manual overlap control.

## Reference and verification links

- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): allowlists, untrusted MIME, size/name controls, private storage and antivirus defense in depth. Signature checks alone are insufficient.
- [GHG Protocol Scope 3 Calculation Guidance](https://ghgprotocol.org/scope-3-calculation-guidance-2), especially [Category 1](https://ghgprotocol.org/sites/default/files/2022-12/Chapter1.pdf): supplier-specific versus hybrid methods, cradle-to-gate boundaries and allocation uncertainty.
- [Acceptance gates and reproducible verification](SUPPLIER_VERIFICATION.md).

These references inform controls and honest boundaries; they are not certifications of this software. The subsequent expanded inventory-XBRL milestone is documented in [XBRL controls](XBRL_CONTROLS.md), including taxonomy-version controls, validation and honest mapping coverage. Partial tagging is not filing compliance.
