# Accepted 13a provider-importer references, before 13b edits/deletion

Captured while the entire production `src/` tree was pristine accepted 13a commit
`9057a6e93183687355549ef1a039c3ebcdca8f51`. Each capture asserts that exact HEAD
and empty full source status, including untracked files. Inputs are synthetic;
no official workbook is redistributed and no network/provider service is called.

Final raw captures on Python 3.11.18, 3.12.16 and 3.13.18 each have decompressed
SHA-256 `e0b903965ed21d2edf52a06848d73f209f1febb98789ce0b07ebc603531ca723`.
The combined immutable fixture, including historical object pickles, has SHA-256:

`b0da1c09642baa870a11cd9f4c6f0e85867bf190af9ad49b1832f25f2385b929`

`provider-importers-before.json.gz` retains **111 reference cases**:

- **78** direct synthetic provider inputs: 18 AIB, 21 DESNZ, 18 EEA and 21 USEEIO.
  Complete ordered factors retain every model field, gas/energy/mix/biogenic/
  upstream link, reporting basis, provenance/source/licence notes and report counter.
- **16** AIB/DESNZ workbook cases: actual synthetic XLSX success/year override,
  missing sheets/year, parsing errors, missing/non-XLSX paths and unavailable
  optional openpyxl. Wrapped real workbook loads retain original read_only/data_only
  arguments and finally-close ordering, including after year/sheet/parse failures.
- **12** complete real CLI command cases, three per provider: success, invalid
  provider input and missing input. Exit/error propagation, stdout/stderr and
  **full emitted CSV bytes** (not just parsed factor hashes) are recorded.
- **Four** EEA local JSON read/wrap/error cases and **one** public metadata matrix
  containing all public function/report constructor signatures.
- **16 historical pickles**: public functions/report classes and one empty report
  instance per provider. They are recorded to check deliberate failure after old
  package deletion, not to promise permanent compatibility or generic remapping.

Only random temporary directory roots and the **ordering of the required-header
set representation** in the original USEEIO invalid-file diagnostic are normalized.
That exact set is parsed and sorted; its entire content, surrounding message,
exception type/cause and every other field remain checked. No generic qualification,
error, factor, numeric, note or output-byte stripping is used. JSON shape/order
canonicalization does not reorder factor lists or CSV bytes.

The preliminary probe's DESNZ workbook parse-error case originally stopped at year
detection; before final capture it received an explicit year so it exercises the
intended parse error and finally close. Formatting/typing fixes were likewise
pre-edit harness changes. All final captures and 111 pristine reference tests ran
on every interpreter **before any production edits**; independent pristine archives
are rechecked too. Never regenerate expected results from migrated implementations.
These bounded synthetic references supplement, not replace, original numerical/
dataset/workflow/browser/PostgreSQL checks. Raw captures/logs/JUnit/scripts stay in
ignored local storage or external artifacts; this intentional fixture is source.
