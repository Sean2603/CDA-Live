# Changelog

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

- `CLAUDE.md`: the contract rules section now points to `.claude/rules/schema-contract.md`, which holds the same five rules. The working agreements in `CLAUDE.md` are unchanged in meaning.
- New `.claude/rules/schema-contract.md`, loaded when `schema/` or `tool/` files are touched.
- `.gitignore`: `/.claude` is now `/.claude/*` with `!/.claude/rules/` so the rules file is tracked. Local `.claude` settings stay ignored.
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
- Added `CLAUDE.md`: content is never committed from chat; tooling and schema changes are committed only when requested.

Content reset to `0.0.1`.

## 2026-11-09 — Repository restarted

- New repository `CDA-Live` replaces the archived `clinical-decision-assessments`.
- Content restarts at version 0.0.1 (corrected from 0.1.0 on 2026-11-12). No content has been published yet.
- Initial structure: empty content folders (including prescribing care-setting folders), schemas and validation tools.
- Added README and this changelog.
