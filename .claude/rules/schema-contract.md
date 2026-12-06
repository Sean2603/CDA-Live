# Schema contract rules

These rules apply when `schema/` or `tool/` files change. They are the contract rules from CDA-Live's `CLAUDE.md`, moved here so they load only when schemas or tooling are touched.

- **Schema changes are cross-repo.** When any `schema/*.json` changes, update the matching checks in `cdm-content-manager` (`src/lib/content-validation.ts`, `src/lib/semantic-validation.ts`), in `clinical-decision-app` (`lib/services/clinical_content_validator.dart` and the relevant models), and in `tool/validate_content.py`. Publication-only rules must not block drafts.
- **Enum, pattern and format changes** must match the same value in all three validators. A value the app cannot render must not be published.
- **Cross-references must resolve.** Every reference, glossary term, category, notice target and medication dependency must exist in its file before publication. Run `validate_references.py`.
- **Removing or renaming a field** is breaking. Add the replacement first, keep both working until the app and CDM have shipped, then remove the old field in a changelog-recorded release.
- **Notices and emergency revocations** are published here independently of a content release. Changes to `clinical_notices/` and the revocation fields in the manifest must be re-checked with `validate_manifest_safety.py`.
