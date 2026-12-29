# Changelog

## 2026-12-29 — Checks on pushes to main (tooling, safety, contract)

- New workflow `.github/workflows/validate-on-main-push.yml` ("Check main after push") runs the validators, tool tests and remote engine parity cases on every push to `main`. Direct pushes previously ran no checks.
- It only reports a failed run; it blocks nothing. The pull request workflow is unchanged.
- No schema, content or `manifest.json` change.
- Bumped CDA from `0.2.25` to `0.2.26`.

## 2026-12-29 — Recovery records check narrowed (tooling)

- The pull request "Recovery records" step in `.github/workflows/validate-clinical-content.yml` now refuses only reserved root paths: `recovery/`, or `recovery-records` / `recovery_records` (optionally `emergency-` prefixed), as a folder or `.json` file, in any case. It previously refused any tracked filename containing "recover".
- New test `tool/test_q674_recovery_records.py`.
- No schema, content or `manifest.json` change.
- Bumped CDA from `0.2.24` to `0.2.25`.

## 2026-12-28 — Medication interaction severity and serious cautions (schema, safety, contract)

- `schema/medication-schema.json`: an interaction `severity` must be `severe`, `moderate` or null. Other text was accepted before.
- New optional medication field `seriousCautions`: each entry must match a `cautions` entry, ignoring surrounding space. `validate_content.py` refuses one that does not.
- New test `tool/test_q362_medication_marks.py`.
- No content or `minimumAppVersion` change. No medication is published, so nothing existing is affected.
- Bumped CDA from `0.2.23` to `0.2.24`.

## 2026-12-28 — Emergency revocations block only on changed files (tooling, safety, contract)

- New `tool/emergency_scope.py`. A change is an emergency revocation only on a `content-review/emergency-revocation-<timestamp>` branch that changes `manifest.json` (and its signature) alone, where only `emergencyRevocations`, `contentVersion` and `updatedAt` differ. Every other change is checked as before.
- For an emergency revocation, `sync_manifest.py` keeps every existing manifest entry instead of rebuilding it from disk, and `generate_reference_usage.py` leaves `reference-usage.json` as it is.
- In the pull request check, content, reference, tooling test and remote engine failures that are unrelated to the revocation are warnings. Manifest safety, revocation amendments, the manifest signature and publication paths still block. Manifest hashes are not compared with disk in an emergency: `sync_manifest.py --check` keeps the existing entries, and a hash mismatch or missing file only warns. The pull request cannot change those entries, because they must equal the base.
- New test `tool/test_q653_emergency_scope.py`.
- No schema, content or `manifest.json` change.
- Bumped CDA from `0.2.22` to `0.2.23`.

## 2026-12-28 — Notice citations in reference usage (tooling, contract)

- `generate_reference_usage.py` now lists references cited by a clinical notice's image or attachment `referenceId`, per notice and at file level. Such entries have type `clinical-notice`.
- New test `tool/test_q654_notice_reference_usage.py`.
- No schema, content or `manifest.json` change. `reference-usage.json` is not regenerated here.
- Bumped CDA from `0.2.21` to `0.2.22`.

## 2026-12-27 — Linked doses, notice citations and optional scoring criteria (tooling, safety)

- `validate_content.py` refuses a medication regimen whose dose, route, frequency, duration, qualifier, age group or population disagrees with its linked prescribing pathway choice. Case and surrounding space are ignored.
- `validate_references.py --strict` now covers clinical notices: a cited reference that is withdrawn, superseded, unverified or unavailable fails, and one with its review due only warns.
- `validate_content.py` refuses a scoring tool with more than one optional criterion (`required: false`), or with one optional criterion and no alternate mode whose `whenOmittedCriterionIds` is exactly that criterion. The app applies a mode only when every listed criterion is unanswered, so it would otherwise band the lower total on the main bands. Withdrawn and superseded tools are exempt.
- New tests `tool/test_q592_dose_match.py`, `tool/test_q603_notice_citations.py` and `tool/test_q613_optional_criteria.py`.
- No schema, content or `manifest.json` change.
- Bumped CDA from `0.2.20` to `0.2.21`.

## 2026-12-27 — Attachment citations in the reference check (tooling, safety)

- `validate_references.py` now counts an attachment's `referenceId` as a citation. A withdrawn, superseded, unverified or unavailable reference cited only by an attachment fails `--strict`, and an unknown id is refused.
- Withdrawn items are still not strictly checked.
- New test `tool/test_q586_attachment_citations.py`.
- No schema, content or `manifest.json` change.
- Bumped CDA from `0.2.19` to `0.2.20`.

## 2026-12-27 — Attachment citations in reference usage (tooling, contract)

- `generate_reference_usage.py` also lists references cited by an attachment's `referenceId`, and now includes `procedures/`.
- New test `tool/test_q539_attachment_reference_usage.py`.
- `test_q386`, `test_q389` and `test_q420` no longer depend on the published floor, version, revocations or content, so they cannot block a publication or revocation.
- No schema, content or `manifest.json` change. `reference-usage.json` is not regenerated here.
- Bumped CDA from `0.2.18` to `0.2.19`.

## 2026-12-25 — Withdrawals, unverified citations and padded titles (tooling, safety)

- `validate_references.py --strict` no longer requires a current reference when only withdrawn items cite it. A reference also cited by a live item is still refused, and unknown cited ids are still refused.
- `validate_content.py` accepts, on withdrawn items only, a scoring `activeWhen` controller that is not an optional choice, and padded nested titles (plus padded top-level titles on scoring tools, blood panels and shared learning). Live items are still refused.
- New test `tool/test_q517_withdrawn_citations.py`.
- No schema, content or `manifest.json` change.
- Cross-repo: CDM's reference staging and commit checks need the same withdrawal exemption.
- Bumped CDA from `0.2.17` to `0.2.18`.

## 2026-12-24 — Manifest signature check (tooling, safety)

- Publication checks accept `manifest.signed.json` and verify its Ed25519 signature against `tool/manifest_trusted_keys.json` (new CI step; `cryptography` pinned). With no trusted key and no signed file the check passes, as today.
- Bumped CDA from `0.2.16` to `0.2.17`.

## 2026-12-24 — Pack floor and blank text rules (tooling, safety, contract)

- `sync_manifest.py` sets the floor for conditional criteria (`activeWhen`) to `0.77.0` (was `0.76.4`).
- `validate_content.py` refuses text that is only whitespace, and leading or trailing spaces in any `title` or `id`.
- New test `tool/test_q453_floor_whitespace.py`.
- No schema, content or `manifest.json` change.
- Cross-repo: CDM `src/lib/app-version-floors.ts` needs the `0.77.0` floor, and the CDM and App content validators need the same blank and padded text rules.
- Bumped CDA from `0.2.15` to `0.2.16`.

## 2026-12-24 — Conditional criterion controllers must be answered (tooling, safety)

- `validate_content.py` refuses a scoring criterion's `activeWhen` whose controlling criterion is optional (`required: false`) or is listed in an alternate mode's `whenOmittedCriterionIds`.
- It also refuses an `activeWhen` whose controlling criterion is not `inputType` `choice`.
- New test `tool/test_scoring_active_when_controller.py`.
- No schema, content or `manifest.json` change.
- Cross-repo: the CDM scoring validator needs the same rule.
- Bumped CDA from `0.2.14` to `0.2.15`.

## 2026-12-23 — Clearer manifest base errors (tooling)

- `sync_manifest.py --check --base-ref` now shows git's own reason when the base manifest cannot be read, and refuses a base manifest that is not a JSON object.
- Added tests for the combined revocation and version floor cases.
- No schema, content or `manifest.json` change.
- Bumped CDA from `0.2.13` to `0.2.14`.

## 2026-12-22 — CI: remote engine parity cases (tooling, CI)

- New CI step "Remote engine parity cases" runs `tool/validate_remote_engines.py` against the candidate tree. It is a new step in the "Validate clinical content" workflow, so a failing parity case blocks the gate.
- The gate's expected outcome count goes from 15 to 16.
- No schema, content or `manifest.json` change. README lists the script as a CI-only check.
- Bumped CDA from `0.2.12` to `0.2.13`.

## 2026-12-22 — Update date and change summary carried into the manifest (tooling, contract)

- `sync_manifest.py` copies `updatedOn` and `changeSummary` from each content file into its manifest entry, so items with an update date appear on the App's Updates screen. A key with no value is omitted; an invalid date stops generation.
- Additive: no field removed or renamed, `schemaVersion` stays 4, `minimumAppVersion` unchanged.
- Prescribing schema descriptions and README updated to match. New test `tool/test_q420_manifest_update_fields.py`.
- `manifest.json` regenerated by `tool/sync_manifest.py --write`.
- Cross-repo: the App already reads both keys. CDM checks the `updatedOn` format for medications and prescribing pathways at publication.
- Bumped CDA from `0.2.11` to `0.2.12`.

## 2026-12-22 — App read behaviour corrected (schema, docs)

- Description-only corrections in `assessment-categories-schema.json`, `blood-panel-schema.json`, `prescribing-schema.json`, `reference-schema.json` and `scoring-tool-schema.json`: fields the App shows or uses are no longer described as not displayed. No rule, field or enum changed.
- README "Known App read behaviour" rewritten to match the App.
- `manifest.json` regenerated by `tool/sync_manifest.py --write` (content baseline `contentVersion` 0.0.10 to 0.0.11, schema hashes and sizes).
- Cross-repo: no validator change needed in CDM or the App; their notes on these fields should match the README.
- Bumped CDA from `0.2.10` to `0.2.11`.

## 2026-12-22 — Publication checks tightened (tooling, safety)

- A content file name must match its id, so a published item cannot be moved to a new path to skip the version check.
- `sync_manifest.py --check --base-ref` refuses changed content without a higher manifest `contentVersion`.
- The revocation amendment check also refuses a lowered `minimumAppVersion` or a weakened update policy.
- Manifest safety validation refuses two revocations with the same type, id and window.
- New tooling tests and contract fixtures. No schema or content change.
- Cross-repo: CDM matches the identifier and required-field rules in 0.172.1; CDM emergency pull-request checks and the App duplicate-revocation check are still to be done.
- Bumped CDA from `0.2.9` to `0.2.10`.

## 2026-12-21 — Schema descriptions mark authoring-only fields (schema, docs)

- Description-only edits in `assessment-categories-schema.json`, `blood-panel-schema.json`, `prescribing-schema.json`, `reference-schema.json` and `scoring-tool-schema.json` state which fields the App stores but does not display. No rule, field or enum changed.
- README: new "Known App read behaviour" section (trimming, forced `ent` icon, `ageGroup` range, reliability lookup by title) and the list of not-for-display fields.
- `manifest.json` regenerated by `tool/sync_manifest.py --write`, which moved the content baseline `contentVersion` from 0.0.9 to 0.0.10 (also `updatedAt`, `downloadSizeBytes` and the five schemas' `schemaSha256` and `schemaSizeBytes`).
- Cross-repo: no validator change needed in CDM or the App.
- Bumped CDA from `0.2.8` to `0.2.9`.

## 2026-12-14 — CI: strict reference check, scoring-band pins removed (tooling, CI)

- CI runs `validate_references.py --strict`, which blocks publication when a cited reference is not current. The step count is unchanged, so the 15-outcome gate stays.
- `tool/contract-fixtures/scoring-bands.json`: the two `divergence` pins (`band-reversed`, `band-reversed-among-others`) are removed now that CDM rejects a reversed band (XR-026). Case notes updated.
- README notes that CI runs the reference check with `--strict`.
- Bumped CDA from `0.2.7` to `0.2.8`.

## 2026-12-14 — CI: revocations not dropped or weakened (tooling, CI, safety)

- New CI step "Revocations not dropped or weakened against base" runs `tool/check_revocation_amendments.py` against the base manifest and refuses a dropped entry, a narrowed window or a weakened action. Self-test: `tool/test_check_revocation_amendments.py`.
- The gate's expected outcome count goes from 14 to 15.
- The first pull request that adds the check cannot pass its own check because the base lacks the script, so it is waived once in GitHub.
- Bumped CDA from `0.2.6` to `0.2.7`.

## 2026-12-14 — Feature availability schema requires all 10 features (schema)

- `schema/app-feature-availability-schema.json`: `features` `minItems` raised from 9 to 10 (`maxItems` stays 10), so a feature file must list all 10 features. The live `app_config/feature-availability.json` already has 10 and passes; a 9-feature copy is refused.
- `manifest.json` regenerated by `tool/sync_manifest.py --write`, which moved the content baseline `contentVersion` from 0.0.7 to 0.0.8 for this schema-only change (also `updatedAt`, `downloadSizeBytes` and that schema's `schemaSha256` and `schemaSizeBytes`).
- Cross-repo: CDM and App validators must also require all 10 features (see the matching entries there).
- Bumped CDA from `0.2.5` to `0.2.6`.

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
