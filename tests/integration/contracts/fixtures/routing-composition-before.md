# Accepted 12b routing and composition references, before 12c

Captured while all `src/` production sources were pristine accepted 12b commit
`635d38dd069e4a679af4cbe55edd1770dc0e05ce`. Each capture asserts that exact HEAD
and an empty entire source status, including untracked files. Synthetic inputs only.

Final independent captures on Python 3.11.18, 3.12.16 and 3.13.18 produced identical
decompressed SHA-256:

`6e912e49b3882a351b2b5e5cf40481f9751c2fe3bbd6efa535061c5ed207d2d8`

The immutable `routing-composition-before.json.gz` contains **51 references**:

**Post-0.15.0 delta (deliberate, not a re-capture).** The assurance pack adds two routes
(`GET /api/periods`, `POST /api/periods/{year}/lock`), four request/response schemas and
one optional `restatement_reason` form field on `POST /api/inventories`, and the assurance completion adds
`GET /api/periods/{year}/assurance`, `POST /api/inventories/{id}/recalculations` and the new
fields on `InventoryOut`, `LineOut`, `PeriodLockOut` and `RestatementOut`. Only those
additions were applied: the OpenAPI `paths`/`components` subtrees gained the new entries
and the ordered route layout grew from 68 to 72 operations. Every other case in the
fixture, including all 49 request scenarios and their headers/bodies, is byte-identical
to the original pre-12c capture.

- Entire OpenAPI document (65 paths), not a subset of schemas or only a hash.
- Ordered **72 registered HTTP operations** (67 distinct handler functions, because
  XBRL export has two decorators): paths, endpoint names, methods, status, tags,
  descriptions, operation IDs, serialization flags and recursive dependency names,
  cache/scopes/order. Callable module/qualnames are deliberately not frozen because
  changing their ownership is this migration's purpose.
- **49 real application HTTP/static/error scenarios**: metadata/factors, inventory,
  classification, disclosure/grid validation/exports, pathways, PCAF, XBRL, supplier
  requests/capabilities, identity, wrong methods, missing resources and redirects.
- All four original global exception mappings, and SPA root/nested/static/API-prefix/
  traversal handling using synthetic files outside/inside its static root.

Only truly nondeterministic or framework-dependent values are normalized: the logout
cookie's expiration **date value only**, filesystem mtime/etag headers, the generated CSV
tempfile basename already normalized by older references, and the 405 `allow` header,
which is compared as the sorted set of **written** methods. HEAD is answered from the GET
handler by design (see the head-to-get middleware), and FastAPI versions disagree about
whether to advertise HEAD in `allow`; the fixture records the written methods, not the
framework's current opinion. Cookie attributes and all other
ordered headers, status, body fields and binary body length/SHA-256 remain checked.

The preliminary pre-edit probe was corrected to traverse FastAPI's lazy included
routers instead of accidentally recording an empty top-level route list, and to
normalize the logout expiration date. These fixes happened before the final
three-interpreter captures and before **any** production edit. No migrated-code
output supplies an expected value. The final 51 tests passed against production-
pristine 12b on every interpreter before extraction; independent pristine archives
are also tested. Never regenerate these expectations from migrated production.

Raw scripts, logs, JUnit and result dumps remain ignored local/external evidence.
The fixture is an intentional source correctness reference, not an execution dump
containing customer data. It supplements existing real workflow/PostgreSQL/browser
checks; it does not prove every possible input or future dependency version.
