# Changelog

## 2026-12-13 — Result-band overlap: strict pairwise rule (tooling, safety)

- `tool/validate_content.py` `validate_result_bands`: bands may overlap only when an escalation has one as `toResultId` and the other in `fromResultIds`; any other overlap is an error. Previously any escalation on the tool disabled the overlap check for every band.
- `tool/contract-fixtures/scoring-bands.json`: new and updated cases for linked and unlinked overlaps. `tool/test_publication_gates.py`: expectation updated (an unlinked overlap is now refused even when escalations exist; a linked overlap is allowed).
- Cross-repo: matches the App's rule. CDM `src/lib/content-validation.ts` already mirrors it (CDM 0.118.7). Decision XR-025 (2026-12-13). Content and `manifest.json` unchanged; the live scoring tools still validate.
- Bumped CDA from `0.2.4` to `0.2.5`.

## 2026-12-12 — Shared contract fixtures (tooling, test)

- `tool/contract-fixtures/`: shared corpus (scoring-bands, clinical-notices, dates) and README. Each case has an expected verdict; known gaps and undecided rules are pinned per repo.
- `tool/test_contract_fixtures.py`: runs the corpus against the CDA validators (22 cases, 0 failed, 1 open).
- Cross-repo: CDM `tests/contract-fixtures.mjs` and App `test/contract_fixtures_test.dart` run the same corpus (separate commits in those repos). XR-025 stays open; XR-026 (CDM accepts a reversed band) is pinned as a known gap.
- Bumped CDA from `0.2.3` to `0.2.4`.

## 2026-12-10 — Manifest safety: strict emergency revocation contract (tooling, safety)

- `tool/validate_manifest_safety.py`: `emergencyRevocations` must be an array (missing, null and non-array are refused; `[]` stays valid). Each revocation needs an `affectedVersions` object with both `minimum` and `maximum` present as `X.Y.Z` strings (null, missing or malformed bounds refused; equal bounds valid, inclusive; inverted refused). `contentId` with surrounding whitespace is refused, as are empty values for `contentType`, `contentId`, `action` and `reason`. Approved contract: Q-010, fourth approval, item 1.
- `tool/test_manifest_safety_versions.py`: cases for each refusal plus a valid list and an empty array.
- Cross-repo: CDM `src/lib/content-validation.ts` / `semantic-validation.ts` and the app's manifest validator/parser must refuse the same cases. Content and `manifest.json` unchanged.
- Bumped CDA from `0.2.2` to `0.2.3`.

## 2026-12-10 — "Validate clinical content" workflow (tooling, CI)

- `.github/workflows/validate-clinical-content.yml`: new pull_request workflow and job named "Validate clinical content" (the status CDM requires). Tooling and schemas are taken from the PR base commit; the PR head is checked out as data only. Runs the publication path allowlist, `validate_content.py --base-ref`, `validate_references.py`, `validate_manifest_safety.py`, `sync_manifest.py --check` and every `tool/test_*.py`; a skipped or failed `checks` job cannot give a passing gate. No secrets.
- `tool/check_publication_paths.py` (+ test): refuses any changed path or change type off CDM's `publicationAllowlist`, and symlinks or submodules.
- Cross-repo: CDM's allowlist in `src/lib/repository/pr-content-rules.ts` must stay identical. GitHub branch protection and the required status are still to be set by the repository owner.
- Bumped CDA from `0.2.1` to `0.2.2`.

## 2026-12-07 — Validator safety and robustness fixes (tooling, schema)

- `schema/clinical-notices-schema.json`: notice `images` items now refer to `#/$defs/clinicalAttachment`; the old `clinicalImageAttachment` reference pointed at nothing and crashed validation for any notice with an image.
- `tool/validate_content.py`: notice `images` get the same path, existence and sha256 checks as `attachments`.
- `tool/validate_manifest_safety.py`: an emergency revocation whose `affectedVersions.minimum` is after its `maximum` (numeric compare) is refused, since it would match no version. Time zone offsets with hour above 23 or minute above 59 are refused, matching the app's strict date parser.
- `tool/validate_content.py`: `validate_result_bands` reports a reversed band (maximumScore below minimumScore). `parse_rfc3339` returns a timedelta from `datetime.min`, so offsets near years 0001 and 9999 no longer raise OverflowError; valid input gives the same ordering. `validate_notice_gates` compares with `is not None`, since a zero timedelta is falsy.
- `tool/validate_content.py`: a non-object JSON item (including a file containing only `null`) is reported instead of crashing or being skipped; a null `categoryIds` is treated as an empty list, and a `categoryIds` that is not a list of strings is reported instead of crashing. `parse_rfc3339` refuses offsets with hour above 23 or minute above 59, as `validate_manifest_safety.py` does.
- `tool/review_content.py`: paths are relative to the repo root, the required field is `id` (not `stableId`), output is ASCII only, and it exits 1 when no JSON files are found.
- Tests: `tool/test_publication_gates.py` (notice images, reversed band, RFC 3339 edge offsets, non-object and null-category items) and new `tool/test_manifest_safety_versions.py` (inverted revocation range, offset range).
- Cross-repo: the app fails closed on an inverted revocation range and mirrors the reversed-band check (app commits of 2026-12-07). CDM still needs a notice image shape check (XR-028) and an offset range check (XR-029).
- Content and `manifest.json` unchanged.
- Bumped CDA from `0.2.0` to `0.2.1`.

## 2026-12-06 — Optional medication regimen qualifier (schema)

- `schema/medication-schema.json`: `indicationRegimen` gains an optional `qualifier` string (1-200 characters), a clinician-authored line shown above the regimen, for example an eligibility condition. Not required; `additionalProperties` stays false.
- `tool/validate_content.py`: the medication indication regimen check refuses a whitespace-only qualifier or one over 200 characters (trimmed), the same rule as the prescribing component qualifier.
- Cross-repo: CDM (`src/lib/content-validation.ts`) and the Clinical Decision App (`clinical_content_validator.dart` and its models) ship matching changes; the field is optional and additive, so content using it must not be published before both have shipped.
- Content and `manifest.json` unchanged.
- Not committed.
- Bumped CDA from `0.1.0` to `0.2.0`.

## 2026-12-06 — Optional component qualifier (schema)

- `schema/prescribing-schema.json`: `medicationComponent` gains an optional `qualifier` string (1-200 characters), a clinician-authored line shown above the component, for example an eligibility condition for an alternative. Not required; `additionalProperties` stays false.
- `tool/validate_content.py`: `prescribing_regimen_errors` refuses a whitespace-only qualifier or one over 200 characters (trimmed).
- Cross-repo: CDM (`src/lib/content-validation.ts`) and the Clinical Decision App (`clinical_content_validator.dart` and its models) must ship their matching changes first, or in the same release, because the field is optional and additive; content using `qualifier` must not be published before both have shipped.
- Content and `manifest.json` unchanged.
- Not committed.
- Bumped CDA from `0.0.4` to `0.1.0`.

## 2026-12-06 — Contract rules moved to a rules file (tooling)

- The contract rules moved into a separate rules file that loads when `schema/` or `tool/` files are touched. The five rules are unchanged.
- New schema-contract rules file, tracked in the repository.
- `.gitignore`: ignores local tool settings but tracks the rules file.
- Validators (`validate_content.py`, `validate_references.py`, `validate_manifest_safety.py`, `sync_manifest.py --check`) all pass. Schemas and content unchanged.
- Bumped CDA from `0.0.3` to `0.0.4`.

## 2026-11-25 — Reference review window (tooling)

- `tool/validate_references.py`: a current reference's `nextReviewDue` is its expiry date. Warning from 7 days before through the expiry day; warning "expired" after it (not a failure; citing expired content is blocked in CDM); publish block (error, with or without `--strict`) from `nextReviewDue` + 90 days (2026-12-31 gives 2027-03-31). Replaces the old overdue warning and the 30-day due-soon warning. CDM owns re-verification and the extension cap.
- `tool/validate_references.py`: removed the duplicate `--strict` "review is overdue" warning for cited references, so each overdue reference gets exactly one message from `review_window()`.
- New `tool/test_reference_review_window.py` (assert-based self-test). Schemas and content unchanged.
- Not committed.
- Bumped CDA from `0.0.2` to `0.0.3`.

## 2026-11-25 — Publication gates (tooling)

- `tool/validate_content.py` now also rejects: overlapping or gapped scoring-tool result bands (per result set and per alternate mode; overlap allowed when the tool has escalations; gap step = finest decimal place used in the set), mirroring the app's `_validateResultBandCoverage`; any `date-time` field that is not a real RFC 3339 date-time and any `date` field that is not a real calendar date (strict regex plus calendar check, because `FormatChecker` passes `date-time` silently); notices whose `expiresOn` is before `effectiveFrom`; notices with an `affectedContentType` whose `affectedContentId` is missing or not a published item of that type; procedures with status `draft`; a feature-availability file that does not list all 10 feature IDs (the legacy 9-feature shape is no longer accepted).
- New `tool/test_publication_gates.py` (assert-based self-test). Schemas and content unchanged; no existing content is rejected.
- Companion CDM change: mirror each rule in `src/lib/content-validation.ts` / `src/lib/semantic-validation.ts` (see CROSS-REPO.md). Not committed.
- Bumped CDA from `0.0.1` to `0.0.2`.

## 2026-11-25 — Prescribing cross-file rules (tooling)

- `tool/validate_content.py` now enforces, for prescribing content: unique `rank` and unique `prescribingChoiceLabel` within a pathway; an explicit `relationship` when a choice has more than one component; no link to a `superseded` pathway (as well as `withdrawn`); no `withdrawn` medicine in an `active` pathway; every pathway component has a matching indication regimen in the medicine (backlink); a medicine's `ageGroup` matches a choice of its pathway; at most one active pathway per condition and care setting.
- Schemas unchanged. Companion CDM change: the same rules in `src/lib/content-validation.ts` and `src/lib/prescribing-cross-links.ts` (see CROSS-REPO.md XR-016).

## 2026-11-25 — ageGroup accepts both

- `schema/medication-schema.json` (`indicationRegimen`) and `schema/prescribing-schema.json` (pathway `regimen`): the `ageGroup` enum is now `"adult"`, `"child"` or `"both"`. `validate_content.py` validates through the schemas, so no code change was needed.
- Content using `"both"` must wait for the App release that accepts it. Until then the app and CDM validators reject it (see CROSS-REPO.md). App ships first, then content.

## 2026-11-19 — Pathway regimens require ageGroup

- `schema/prescribing-schema.json`: each pathway `regimen` now has a required `ageGroup` field, either `"adult"` or `"child"`.
- Pathway regimens must set `ageGroup`. The CDM authoring editor must be updated before content is published. Breaking: the app ships first, then content that uses the field.

## 2026-11-19 — Medication regimens require ageGroup

- `schema/medication-schema.json`: each `indicationRegimen` now has a required `ageGroup` field, either `"adult"` or `"child"`. `population` is unchanged (free text).
- Published medication content must set `ageGroup` on every regimen. `validate_content.py` reports a missing or other value through the schema check.
- Breaking: the app update ships first, then content that uses the field. CDM validators and the app model must match (see CROSS-REPO.md).

## 2026-11-17 — Attachment folder rule relaxed

- `tool/validate_content.py` no longer requires `attachments/<content-kind>/` (for example `attachments/blood_panels/`). Attachments may sit in any lowercase category or content-kind folder under `attachments/`, matching how CDM stores them (`attachments/<category>/...`). Schemas are unchanged (they already require only the `attachments/` prefix). Path-escape, extension, existence and SHA-256 checks are unchanged.
- Companion CDM entry: attachment paths built from category folders are now accepted by full-repository validation.

## 2026-11-12 — Formal content reset

**Clinical Decision Assessments (CDA) reset to 0.0.1.**

- All content starts again at version 0.0.1. Earlier version numbers from the archived `clinical-decision-assessments` repository do not apply.
- The repository restart entry below previously recorded 0.1.0. That was corrected to 0.0.1.
- README updated: version, naming (CDA = Clinical Decision Assessments; CDM is the backend; App is the iOS/Android app), and the rule that content is published only through CDM.
- Added repository working rules: content is never committed from chat; tooling and schema changes are committed only when requested.

Content reset to `0.0.1`.

## 2026-11-09 — Repository restarted

- New repository `CDA-Live` replaces the archived `clinical-decision-assessments`.
- Content restarts at version 0.0.1 (corrected from 0.1.0 on 2026-11-12). No content has been published yet.
- Initial structure: empty content folders (including prescribing care-setting folders), schemas and validation tools.
- Added README and this changelog.
