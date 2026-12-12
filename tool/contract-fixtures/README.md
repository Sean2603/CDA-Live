# Contract fixtures

Shared cases for the validation contract. Tooling only: never content, never in `manifest.json`, never published.

Each `*.json` file holds one `family` of `cases`. A case has `id` (unique), `check` (what is exercised), `input`, `expect` and `rule` (a stable key shared by every runner).

- `expect` is `accept` or `reject`. CDA is the authority.
- `expect: "DECISION-PENDING"` marks an unresolved rule. The case carries `pinned` (the verdict each repo gives today) and `decision` (the XR item). A runner asserts its own pinned verdict and reports the case as open.
- Synthetic ids start with `fixture-`.

Runners: `tool/test_contract_fixtures.py` (CDA). CDM and App runners are planned (see `reviews/contract-fixtures-design-2026-12-12.md` in the platform folder).
