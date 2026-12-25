# Contract fixtures

Shared cases for the validation contract. Tooling only: never content, never in `manifest.json`, never published.

Each `*.json` file holds one `family` of `cases`. A case has `id` (unique), `check` (what is exercised), `input`, `expect` and `rule` (a stable key shared by every runner).

- `expect` is `accept` or `reject`. CDA is the authority.
- `expect: "DECISION-PENDING"` marks an unresolved rule. The case carries `pinned` (the verdict each repo gives today) and `decision` (the XR item). A runner asserts its own pinned verdict and reports the case as open.
- Synthetic ids start with `fixture-`.

- `divergence` (optional, `{cda, cdm, app}`) pins a known gap: the named repo asserts that verdict instead of `expect`. `expect` stays the intended contract and `decision` names the item. Runners report the case as known.

Runners: `tool/test_contract_fixtures.py` (CDA), `cdm-content-manager/tests/contract-fixtures.mjs` (CDM), `clinical-decision-app/test/contract_fixtures_test.dart` (App). Checks: result-bands, notice-gates, date-time, calendar-date, blood-panel-id, prominent-url, attachment-dimension.
