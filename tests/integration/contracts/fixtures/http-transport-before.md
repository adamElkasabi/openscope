# Accepted 11c HTTP DTO contracts, before Step 12a

Captured from pristine production sources at commit
`ba2923ebe37eebac96c3cbc56fe042f15b6f567b`, before moving any DTO. Capture asserted
that HEAD and an empty `git status --porcelain --untracked-files=all -- src` matched.
All values are synthetic, not user/workspace data. These intentional contract
fixtures are source; raw logs and capture scripts remain external evidence.

- 50 explicit historical model exports; 639 named scenarios, each tested through
  both Python and JSON validation. Full validation and serialization JSON schemas,
  signatures, dumps (including unset-field semantics), structured validation error
  title/location/context/input, and protocol-4 historical class/instance pickles.
- `http-transport-before-py311.json.gz`: Python 3.11.18, decompressed SHA-256
  `41baa0992a88afe4232029a58f53dc299ecaad217987a5146c74d36c4043ebce`.
- `http-transport-before-py312plus.json.gz`: Python 3.12.16 and 3.13.18 independently
  produced identical decompressed SHA-256
  `25c0b73e92f3b6f7c9401d2f26fd11d57d80f3e6f10e4d8e2265c44ada66503a`.
  The only cross-version differences are the genuine `typing.Annotated` signature
  representation on Python 3.11; schemas, wire results and pickles are identical.
- Preliminary 612-case capture was expanded to 639 cases while **all production
  sources were still pristine** (enum rejection, large upper-bound rejection,
  trimmed text and unchanged allocation period behavior); no extracted-code
  result was used to create or update expectations.
- All 689 parametrized contract tests passed against pristine 11c independently
  on each interpreter before extraction. An archived pristine tree is checked
  again in verification. Do not regenerate these fixtures from extracted code.

`support_transport_contracts.py` preserves exceptional float/error values without
discarding diagnostics and qualifies only the explicit migrated DTO names when
comparing signatures. New native module ownership is deliberate; old pickle
loads are temporarily supported through identity aliases, not forged `__module__`
values. Step 13 must delete those aliases and provide explicit migration guidance.

Schema generation is the already accepted Pydantic environment, not an assertion
of compatibility with every future Pydantic release. This bounded synthetic probe
set supplements existing end-to-end API/identity/supplier/XBRL tests; it does not
prove equivalence for every possible input.
