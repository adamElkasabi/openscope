# Accepted 12c I/O references, captured before 13a deletion

Captured with the entire production source tree pristine at accepted 12c
`a02e80ea8069077d363c272caed2cd02d55b3a23`. Each capture asserts that HEAD and
an empty complete `src/` status, including untracked files. No customer data or
network/provider calls are involved.

`io-closure-before.json.gz` has **55 cases**: public signatures/column lists,
35 activity CSV cases, nine result CSV cases and ten JSON cases. It also records
three genuine historical public-function pickles **to verify their deliberate
failure after actual module deletion**, not as a promise of continuing compatibility.

Decompressed fixture SHA-256:

`ec82b5102fac332c274c05033c31f2091886b872dd71982b53480f172bbb20bc`

Independent raw captures on supported interpreters produced:

| Python | Decompressed raw capture SHA-256 |
|---|---|
| 3.11.18 | `ba9d773fe22e54c31ca3afd119c99c2ad0d0389d234979328f0f60a579a01551` |
| 3.12.16 | `ba9d773fe22e54c31ca3afd119c99c2ad0d0389d234979328f0f60a579a01551` |
| 3.13.18 | `69716942420fe75fdcd9b28cf2f8d9de91659f6cc3d451245a080dc1529e497e` |

**54 cases are identical across all three.** The remaining unsupported-JSON-key
case has a real standard-library TypeError message difference: 3.11/3.12 say
`not date`, while 3.13 says `not datetime.date`. The fixture preserves each exact
message in its interpreter-specific section. It does **not** remove qualifications
or normalize away that error. Every version's final 55 reference tests passed on
pristine accepted 12c before extraction; independent archives are checked too.

Inputs exercise BOM/UTF-8 errors, quoting/embedded newlines, whitespace and missing
values, duplicate/unknown/unheaded/ragged columns, record-level error numbering,
required headers, scopes/methods/dates/price year, invalid/nonfinite values and
missing paths/directories. Writer probes retain **complete bytes**, CRLF, quoting,
Unicode/gas/trace order, precision, headers, overwrite/truncation, single-pass
iterator effects and partial output on failure; mutable column reordering is
restored in `finally`. JSON probes retain exact indentation/escaping/date/datetime/
tuple/nonfinite behavior and error classes/messages/causes.

Only random temporary-directory roots become `<root>` in filesystem diagnostics.
No value/column/number/message/byte stripping or migrated-code expected-output
capture is used. Preliminary probe typing/line-wrapping was corrected while source
was pristine, without changing these final outputs. Never regenerate expected
values from migrated production. Raw scripts/logs/JUnit remain ignored/external
artifacts; this is an intentional synthetic source correctness fixture.
