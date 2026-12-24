# Final refinement

This pass follows the completed Step 15 ownership/lifecycle increment. It polishes
maintenance surfaces rather than introducing another application refactor.

## Scope

- The production Python modules, test cases and frozen references remain unchanged.
  The dashboard changes only its two source-repository hyperlinks to this fork;
  upstream attribution remains in the README. No accounting method, HTTP schema, authentication
  policy, persistence model or dependency version is altered.
- The distribution includes a PEP 561 `py.typed` marker for the existing inline
  annotations. This changes type-discovery metadata, not runtime behavior.
- Verification/unit/OpenAPI scripts have explicit entry points, so importing their
  helpers does not execute a suite or write a schema. OpenAPI output remains sorted
  UTF-8 JSON; command help documents the output argument. Database disposal still
  runs on exceptional schema generation.
- The ESLint feature glob covers the same current owners and future feature
  directories without maintaining a duplicate feature list.
- A standard-library-only documentation check validates local Markdown file
  destinations in root, docs and web guides. It is not a full Markdown parser:
  remote URLs, heading fragments and fenced examples are intentionally outside its
  scope. CI runs it alongside the existing gates.
- The documentation index, current verification hub and web guide now reflect the
  final architecture. Historical milestone counts remain attributed to their
  original increments; they are not promoted to current evidence. Broken moved-file
  links, obsolete browser commands and an unverified deployment advertisement are
  corrected.

## Verification and delivery

Use [CONTRIBUTING.md](../../CONTRIBUTING.md) for current acceptance commands.
The final-refinement delivery report and ignored/CI artifacts identify the exact
revision and checks actually executed. Do not infer a new hosted CI run, deployment,
SMTP delivery, antivirus effectiveness or certification from these source notes.
Existing npm audit findings and all documented accounting/security limits remain
visible. No dependency upgrade or warning suppression is included in this pass.

Distribute the complete source into a new empty directory, or use a deletion-aware
patch against its named baseline. Overlay extraction cannot remove obsolete files.
