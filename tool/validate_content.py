#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
ATTACHMENT_TOKEN_RE = re.compile(r"\{\{attachment:([^}|]+)(?:\|([^}]+))?\}\}")
IMAGE_TOKEN_RE = re.compile(r"\{\{image:([^}|]+)(?:\|([^}]+))?\}\}")
STABLE_ID_RE = re.compile(r"(?<![A-Za-z0-9_])@([a-z0-9][a-z0-9_-]*)")

COLLECTIONS = {
    "assessment": {"directory":ROOT/"assessments","schema":ROOT/"schema"/"assessment-schema.json","versionField":"version","allowEmpty":True},
    "guideline": {"directory":ROOT/"guidelines","schema":ROOT/"schema"/"guideline-schema.json","versionField":"contentVersion","allowEmpty":True},
    "procedure": {"directory":ROOT/"procedures","schema":ROOT/"schema"/"procedure-schema.json","versionField":"version","allowEmpty":True},
    "scoring-tool": {"directory":ROOT/"scoring_tools","schema":ROOT/"schema"/"scoring-tool-schema.json","versionField":"version","allowEmpty":True},
    "blood-panel": {"directory":ROOT/"blood_panels","schema":ROOT/"schema"/"blood-panel-schema.json","versionField":"version","allowEmpty":True},
    "medication": {"directory":ROOT/"medications","schema":ROOT/"schema"/"medication-schema.json","versionField":"version","allowEmpty":True},
    "prescribing": {"directory":ROOT/"prescribing","schema":ROOT/"schema"/"prescribing-schema.json","versionField":"version","allowEmpty":True},
    "shared-learning": {"directory":ROOT/"shared_learning","schema":ROOT/"schema"/"shared-learning-schema.json","versionField":"version","allowEmpty":True},
}

FEATURE_AVAILABILITY_PATH = ROOT / "app_config" / "feature-availability.json"
FEATURE_AVAILABILITY_SCHEMA_PATH = ROOT / "schema" / "app-feature-availability-schema.json"
KNOWN_APP_FEATURE_IDS = {
    "assessments", "bloods", "procedures", "scoring-tools", "guidelines", "medications",
    "prescribing", "cpd-hub", "notes", "todo",
}
APP_FEATURE_STATES = {"enabled", "hidden"}

def validate_app_feature_availability(errors: list[str]) -> dict | None:
    document = load_json(FEATURE_AVAILABILITY_PATH, errors)
    schema = load_json(FEATURE_AVAILABILITY_SCHEMA_PATH, errors)
    if document is None or schema is None:
        return None
    validate_text_whitespace(document, FEATURE_AVAILABILITY_PATH, errors)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for error in sorted(validator.iter_errors(document), key=lambda item: list(item.absolute_path)):
        location = ".".join(str(part) for part in error.absolute_path) or "document"
        errors.append(f"{FEATURE_AVAILABILITY_PATH}:{location}: {error.message}")
    features = document.get("features")
    if not isinstance(features, list):
        return document
    seen: set[str] = set()
    for index, feature in enumerate(features):
        if not isinstance(feature, dict):
            continue
        feature_id = feature.get("id")
        state = feature.get("state")
        if isinstance(feature_id, str):
            if feature_id in seen:
                errors.append(f"{FEATURE_AVAILABILITY_PATH}:features[{index}]: duplicate feature id {feature_id}.")
            seen.add(feature_id)
            if feature_id not in KNOWN_APP_FEATURE_IDS:
                errors.append(f"{FEATURE_AVAILABILITY_PATH}:features[{index}]: unknown feature id {feature_id}.")
        if isinstance(state, str) and state not in APP_FEATURE_STATES:
            errors.append(f"{FEATURE_AVAILABILITY_PATH}:features[{index}]: invalid state {state}.")
    missing = sorted(KNOWN_APP_FEATURE_IDS - seen)
    if missing:
        errors.append(f"{FEATURE_AVAILABILITY_PATH}: missing required feature ids: {', '.join(missing)}.")
    extra = sorted(seen - KNOWN_APP_FEATURE_IDS)
    if extra:
        errors.append(f"{FEATURE_AVAILABILITY_PATH}: unknown feature ids: {', '.join(extra)}.")
    return document

def load_json(path: Path, errors: list[str]) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"Missing required file: {path}")
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {path}: line {exc.lineno}, column {exc.colno}: {exc.msg}")
    return None

def version_parts(value: str) -> tuple[int,int,int]:
    if not SEMVER.fullmatch(value):
        raise ValueError(f"Invalid semantic version: {value!r}")
    return tuple(int(part) for part in value.split("."))

def git_output(*args: str) -> str:
    return subprocess.run(["git",*args],check=True,capture_output=True,text=True).stdout

def changed_files(base_ref: str) -> set[str]:
    merge_base = git_output("merge-base",base_ref,"HEAD").strip()
    output = git_output("diff","--name-only","--diff-filter=ACMRTD",f"{merge_base}...HEAD")
    return {line.strip().replace("\\","/") for line in output.splitlines() if line.strip()}

def load_json_from_git(ref: str, relative_path: str) -> dict | None:
    try:
        return json.loads(git_output("show",f"{ref}:{relative_path}"))
    except subprocess.CalledProcessError:
        return None

def assessment_reference_ids(value: dict) -> set[str]:
    ids = set(value.get("references",[]))
    for section in value.get("sections",[]):
        for item in section.get("items",[]):
            ids.update(item.get("references",[]))
            imaging = item.get("imagingGuidance")
            if isinstance(imaging,dict):
                ids.update(imaging.get("references",[]))
    return ids

def document_reference_ids(kind: str, value: dict) -> set[str]:
    if kind == "assessment":
        return assessment_reference_ids(value)
    if kind in {"guideline","medication","prescribing","shared-learning"}:
        return set(value.get("references",[]))
    return set(value.get("referenceIds",[]))

def _binary_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()

def _validate_attachments(kind: str, value: dict, source_path: Path,
                          known_reference_ids: set[str], errors: list[str]) -> None:
    # Notice `images` use the clinicalAttachment shape, so they get the same path/hash checks.
    for key in ("attachments","images"):
        if key == "images" and kind != "clinical-notice":
            continue
        _validate_attachment_list(key,value,source_path,known_reference_ids,errors)

def _validate_attachment_list(key: str, value: dict, source_path: Path,
                              known_reference_ids: set[str], errors: list[str]) -> None:
    attachments = value.get(key,[])
    if not isinstance(attachments,list):
        return
    seen_ids = set()
    allowed_extensions = {".png",".jpg",".jpeg",".webp",".pdf",".docx",".xlsx",".csv",".pptx",".txt",".md"}
    for index, attachment in enumerate(attachments):
        prefix = f"{source_path}:{key}[{index}]"
        if not isinstance(attachment,dict):
            continue
        attachment_id = attachment.get("id")
        if isinstance(attachment_id,str):
            if attachment_id in seen_ids:
                errors.append(f"{prefix}: duplicate attachment id {attachment_id}.")
            seen_ids.add(attachment_id)
        rel = attachment.get("path")
        if not isinstance(rel,str):
            continue
        normalized = rel.replace("\\","/")
        if normalized.startswith("/") or ".." in Path(normalized).parts:
            errors.append(f"{prefix}: attachment path must stay inside the repository attachments directory.")
            continue
        parts = normalized.split("/")
        if len(parts) < 3 or parts[0] != "attachments":
            errors.append(f"{prefix}: attachment path must start with attachments/.")
            continue
        # CDM stores attachments under a category folder (attachments/<category>/...) or the content-kind folder.
        if not re.fullmatch(r"[a-z0-9_-]+", parts[1]):
            errors.append(f"{prefix}: attachment folder must be a lowercase category or content-kind folder name (letters, digits, - or _), got {parts[1]!r}.")
        attachment_path = ROOT / normalized
        if attachment_path.suffix.lower() not in allowed_extensions:
            errors.append(f"{prefix}: unsupported attachment extension {attachment_path.suffix}.")
        if not attachment_path.exists():
            errors.append(f"{prefix}: referenced attachment does not exist: {normalized}.")
        elif not attachment_path.is_file():
            errors.append(f"{prefix}: referenced attachment is not a file: {normalized}.")
        else:
            expected_hash = attachment.get("sha256")
            if isinstance(expected_hash,str) and _binary_sha256(attachment_path) != expected_hash.lower():
                errors.append(f"{prefix}: sha256 does not match {normalized}.")
        if attachment.get("label") == "__inline_only__" and attachment.get("type") != "image":
            errors.append(f"{prefix}: inline-only media must use attachment type 'image'.")
        reference_id = attachment.get("referenceId")
        if isinstance(reference_id,str) and reference_id and reference_id not in known_reference_ids:
            errors.append(f"{prefix}: unknown referenceId {reference_id}.")
        governance = attachment.get("replacementGovernance")
        if isinstance(governance,dict):
            previous_path = governance.get("previousPath")
            if previous_path == rel:
                errors.append(f"{prefix}: replacement must use a new versioned attachment path.")
            if isinstance(previous_path,str):
                previous_file = ROOT / previous_path
                if not previous_file.exists():
                    errors.append(f"{prefix}: previous attachment must remain in the repository: {previous_path}.")
                elif isinstance(governance.get("previousSha256"),str) and _binary_sha256(previous_file) != governance["previousSha256"].lower():
                    errors.append(f"{prefix}: previousSha256 does not match {previous_path}.")
            if governance.get("clinicalMeaningChanged") is True and governance.get("requiresRevalidation") is not True:
                errors.append(f"{prefix}: clinicalMeaningChanged=true requires requiresRevalidation=true.")
            if governance.get("sourceChecked") is not True:
                errors.append(f"{prefix}: replacement source/reference must be confirmed.")
            validation = value.get("clinicalValidation")
            if governance.get("clinicalMeaningChanged") is True and isinstance(validation,dict) and validation.get("validated") is True:
                errors.append(f"{prefix}: clinically meaningful attachment replacement requires parent content to return to unvalidated status.")

# Types whose top-level title the app compares untrimmed with the manifest.
RAW_TITLE_KINDS = {"scoring-tool", "blood-panel", "shared-learning"}

def validate_text_whitespace(value, label, errors: list[str], path: str = "", withdrawn_kind: str | None = None) -> None:
    """The app trims text: a blank string reads as missing, and a padded title or id no longer matches the manifest."""
    if isinstance(value, str):
        if value and not value.strip():
            errors.append(f"{label}:{path}: text must not be only whitespace.")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_text_whitespace(child, label, errors, f"{path}[{index}]", withdrawn_kind)
    elif isinstance(value, dict):
        for key, child in value.items():
            here = f"{path}.{key}" if path else key
            # A withdrawal may keep padding only where the app still loads the pack.
            exempt = key == "title" and withdrawn_kind is not None and (here != "title" or withdrawn_kind in RAW_TITLE_KINDS)
            if key in {"title", "id"} and not exempt and isinstance(child, str) and child.strip() and child != child.strip():
                errors.append(f"{label}:{here}: must not have leading or trailing spaces.")
            validate_text_whitespace(child, label, errors, here, withdrawn_kind)

def _walk_strings(item, item_path="content"):
    if isinstance(item,str):
        yield item_path,item
    elif isinstance(item,list):
        for index, child in enumerate(item):
            yield from _walk_strings(child,f"{item_path}[{index}]")
    elif isinstance(item,dict):
        for key, child in item.items():
            if key not in {"attachments","images"}:
                yield from _walk_strings(child,f"{item_path}.{key}")

def _validate_inline_tokens(value: dict, source_path: Path, attachments_by_id: dict[str,dict],
                            stable_ids: set[str], errors: list[str],
                            allow_image_tokens: bool = False) -> None:
    inline_image_ids: set[str] = set()
    for _, text in _walk_strings(value):
        for match in IMAGE_TOKEN_RE.finditer(text):
            inline_image_ids.add(match.group(1).strip())
    for attachment_id, attachment in attachments_by_id.items():
        if attachment.get("label") == "__inline_only__":
            if not allow_image_tokens:
                errors.append(f"{source_path}:attachments: inline-only media is currently supported only in assessment content.")
            elif attachment_id not in inline_image_ids:
                errors.append(f"{source_path}:attachments: inline-only image '{attachment_id}' must be referenced by an image token in the same assessment.")
    for item_path,text in _walk_strings(value):
        for match in ATTACHMENT_TOKEN_RE.finditer(text):
            attachment_id = match.group(1).strip()
            if attachment_id not in attachments_by_id:
                errors.append(f"{source_path}:{item_path}: attachment token '{attachment_id}' does not resolve to an attachment on this content item.")
        for match in IMAGE_TOKEN_RE.finditer(text):
            attachment_id = match.group(1).strip()
            if not allow_image_tokens:
                errors.append(f"{source_path}:{item_path}: image token '{attachment_id}' is currently supported only in assessment content.")
                continue
            attachment = attachments_by_id.get(attachment_id)
            if attachment is None:
                errors.append(f"{source_path}:{item_path}: image token '{attachment_id}' does not resolve to an attachment on this content item.")
            elif attachment.get("type") != "image":
                errors.append(f"{source_path}:{item_path}: image token '{attachment_id}' must reference an attachment with type 'image'.")
        for match in STABLE_ID_RE.finditer(text):
            stable_id = match.group(1)
            if stable_id not in stable_ids:
                errors.append(f"{source_path}:{item_path}: stable link '@{stable_id}' does not resolve to governed app content.")

def _attachments_by_id(value: dict) -> dict[str,dict]:
    return {
        item.get("id"): item for item in value.get("attachments",[])
        if isinstance(item,dict) and isinstance(item.get("id"),str)
    }

def _validate_prominent_resources(value: dict, source_path: Path, errors: list[str]) -> None:
    attachment_ids = _attachments_by_id(value).keys()
    for index, resource in enumerate(value.get("prominentResources",[])):
        if not isinstance(resource,dict):
            continue
        if resource.get("sourceType") == "attachment":
            attachment_id = resource.get("attachmentId")
            if attachment_id not in attachment_ids:
                errors.append(f"{source_path}:prominentResources[{index}]: attachmentId {attachment_id!r} does not resolve to an attachment on this content item.")
        elif resource.get("sourceType") == "url":
            # The app rejects the whole pack for a non-web URL resource.
            url = resource.get("url")
            if not isinstance(url,str) or not re.match(r"^https?://[^/\s]+",url):
                errors.append(f"{source_path}:prominentResources[{index}]: url {url!r} must be an absolute http(s) URL.")

def _validate_procedure_step_images(value: dict, source_path: Path, errors: list[str]) -> None:
    image_ids = {
        item.get("id") for item in value.get("attachments",[])
        if isinstance(item,dict) and item.get("type") == "image"
    }
    for index, step in enumerate(value.get("steps",[])):
        if not isinstance(step,dict):
            continue
        image_id = step.get("imageAttachmentId")
        if image_id is not None and image_id not in image_ids:
            errors.append(f"{source_path}:steps[{index}]: imageAttachmentId {image_id!r} does not resolve to an image attachment on this procedure.")

def _validate_scoring_active_when(value: dict, source_path: Path, errors: list[str]) -> None:
    # Mirrors the app's and the parity engine's handling of conditional criteria:
    # a criterion whose activeWhen does not resolve would be silently dropped
    # from scoring, so the pack must not ship it.
    criteria = [item for item in value.get("criteria",[]) if isinstance(item,dict)]
    choices_by_criterion = {
        item.get("id"): {
            choice.get("id") for choice in item.get("choices",[])
            if isinstance(choice,dict)
        }
        for item in criteria
    }
    controllers = {
        item["activeWhen"]["criterionId"] for item in criteria
        if isinstance(item.get("activeWhen"),dict)
        and isinstance(item["activeWhen"].get("criterionId"),str)
    }
    # An unanswered controller would leave the conditional criterion undecidable.
    optional_ids = {item.get("id") for item in criteria if item.get("required") is False}
    omittable_ids = {
        criterion_id for mode in value.get("alternateModes",[]) if isinstance(mode,dict)
        for criterion_id in mode.get("whenOmittedCriterionIds",[])
    }
    input_types = {item.get("id"):item.get("inputType") for item in criteria}
    for item in criteria:
        active_when = item.get("activeWhen")
        if not isinstance(active_when,dict):
            continue
        label = f"{source_path}:criteria[{item.get('id')!r}].activeWhen"
        controller_id = active_when.get("criterionId")
        choice_id = active_when.get("equalsChoiceId")
        if controller_id == item.get("id"):
            errors.append(f"{label}: a criterion cannot depend on itself.")
            continue
        if controller_id not in choices_by_criterion:
            errors.append(f"{label}: criterionId {controller_id!r} does not resolve to a criterion on this tool.")
            continue
        if choice_id not in choices_by_criterion[controller_id]:
            errors.append(f"{label}: equalsChoiceId {choice_id!r} is not a choice of criterion {controller_id!r}.")
        # A withdrawn tool is exempt (as in CDM): the app loads it, and the rule must not block withdrawal.
        if value.get("status") != "withdrawn":
            # Only a choice input records a choice id; any other type never matches.
            if input_types[controller_id] != "choice":
                errors.append(f"{label}: controller criterion {controller_id!r} must have inputType choice.")
            if controller_id in optional_ids:
                errors.append(f"{label}: controller criterion {controller_id!r} must not be optional (required: false).")
            if controller_id in omittable_ids:
                errors.append(f"{label}: controller criterion {controller_id!r} must not be listed in an alternate mode's whenOmittedCriterionIds.")
        # A controller that is itself conditional would need resolving in order,
        # which neither engine does.
        if item.get("id") in controllers:
            errors.append(f"{label}: criterion {item.get('id')!r} is itself a controller, so it must not be conditional.")

def _validate_scoring_optional_criteria(value: dict, source_path: Path, errors: list[str]) -> None:
    # The app applies an alternate mode only when every criterion it lists is unanswered; otherwise the lower
    # sum is scored on the main bands and reads as lower risk. So: one optional criterion at most, with a mode
    # listing exactly that one. Retired tools are exempt so withdrawal is never blocked.
    if value.get("status") in {"withdrawn","superseded"}:
        return
    optional_ids = [item.get("id") for item in value.get("criteria",[]) if isinstance(item,dict) and item.get("required") is False]
    if len(optional_ids) > 1:
        errors.append(f"{source_path}:criteria: only one criterion may be optional (required: false), found {', '.join(repr(i) for i in optional_ids)}.")
    elif optional_ids and not any(
        mode.get("whenOmittedCriterionIds") == optional_ids
        for mode in value.get("alternateModes",[]) if isinstance(mode,dict)
    ):
        errors.append(f"{source_path}:criteria[{optional_ids[0]!r}]: optional criterion (required: false) needs an alternate mode whose whenOmittedCriterionIds is exactly that criterion.")

def _validate_scoring_escalations(value: dict, source_path: Path, errors: list[str]) -> None:
    # Mirrors ClinicalContentValidator.validateScoringTool in the app, which
    # rejects the whole pack for an escalation it could not apply safely.
    escalations = value.get("escalations",[])
    if not isinstance(escalations,list) or not escalations:
        return
    evaluation = value.get("evaluation")
    kind = evaluation.get("kind") if isinstance(evaluation,dict) else None
    if kind not in {"sum","required-sum"}:
        errors.append(f"{source_path}:escalations: evaluation kind {kind!r} does not support escalations (only 'sum' and 'required-sum').")
    known_result_ids = {
        result.get("id") for result in value.get("results",[])
        if isinstance(result,dict)
    }
    for mode in value.get("alternateModes",[]):
        if isinstance(mode,dict):
            known_result_ids.update(
                result.get("id") for result in mode.get("results",[])
                if isinstance(result,dict)
            )
    for index, escalation in enumerate(escalations):
        if not isinstance(escalation,dict):
            continue
        referenced = [escalation.get("toResultId"),*escalation.get("fromResultIds",[])]
        unknown = sorted({str(item) for item in referenced if item not in known_result_ids})
        if unknown:
            errors.append(f"{source_path}:escalations[{index}]: result IDs {', '.join(unknown)} do not resolve to a result on this scoring tool.")

# --- Publication gates (mirror the app's ClinicalContentValidator; they only reject more content) ---
RFC3339_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})[Tt](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?([Zz]|[+-](\d{2}):(\d{2}))\Z", re.ASCII)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z", re.ASCII)

def parse_rfc3339(value) -> timedelta | None:
    """Real RFC 3339 date-time (calendar-checked, offset required) or None. FormatChecker passes date-time silently without extra packages."""
    match = RFC3339_RE.match(value) if isinstance(value, str) else None
    if not match:
        return None
    year, month, day, hour, minute, second = (int(match.group(i)) for i in range(1, 7))
    offset = timedelta()
    if match.group(7) not in ("Z", "z"):
        off_h, off_m = int(match.group(8)), int(match.group(9))
        if off_h > 23 or off_m > 59:
            return None
        offset = timedelta(hours=off_h, minutes=off_m) * (-1 if match.group(7)[0] == "-" else 1)
    try:
        # shortcut: leap second :60 is rejected, revisit if a source ever emits one.
        # timedelta arithmetic from datetime.min cannot overflow, unlike datetime minus offset near 9999 or 0001.
        return (datetime(year, month, day, hour, minute, second) - datetime.min) - offset
    except ValueError:
        return None

def is_calendar_date(value) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True

_FORMAT_FIELDS: dict[Path, dict[str, str]] = {}

def schema_format_fields(schema_path: Path) -> dict[str, str]:
    """Property name -> 'date' / 'date-time' for every such property anywhere in the schema (nested and $defs included)."""
    if schema_path not in _FORMAT_FIELDS:
        found: dict[str, str] = {}
        def walk(node):
            if isinstance(node, dict):
                for name, sub in (node.get("properties") or {}).items():
                    if isinstance(sub, dict) and sub.get("format") in ("date", "date-time"):
                        found[name] = sub["format"]
                for child in node.values():
                    walk(child)
            elif isinstance(node, list):
                for child in node:
                    walk(child)
        walk(json.loads(schema_path.read_text(encoding="utf-8")))
        _FORMAT_FIELDS[schema_path] = found
    return _FORMAT_FIELDS[schema_path]

def validate_date_fields(value, schema_path: Path, label, errors: list[str], path: str = "") -> None:
    fields = schema_format_fields(schema_path)
    if isinstance(value, dict):
        for key, child in value.items():
            here = f"{path}.{key}" if path else key
            fmt = fields.get(key)
            if isinstance(child, str) and fmt:
                ok = parse_rfc3339(child) is not None if fmt == "date-time" else is_calendar_date(child)
                if not ok:
                    errors.append(f"{label}:{here}: {child!r} is not a real {'RFC 3339 date-time' if fmt == 'date-time' else 'calendar date (YYYY-MM-DD)'}.")
            else:
                validate_date_fields(child, schema_path, label, errors, here)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_date_fields(child, schema_path, label, errors, f"{path}[{index}]")

def validate_result_bands(value: dict, source_path, errors: list[str]) -> None:
    """Mirrors ClinicalContentValidator._validateResultBandCoverage in the app."""
    sets = [value.get("results", [])] + [m.get("results", []) for m in value.get("alternateModes", []) if isinstance(m, dict)]
    # An escalation target may share a range with a band it escalates from; every other overlap is an error.
    linked = set()
    for e in value.get("escalations") or []:
        if isinstance(e, dict) and isinstance(e.get("fromResultIds"), list):
            for src in e["fromResultIds"]:
                linked.add((e.get("toResultId"), src))
                linked.add((src, e.get("toResultId")))
    for bands in sets:
        bands = [b for b in bands if isinstance(b, dict)
                 and isinstance(b.get("minimumScore"), (int, float)) and isinstance(b.get("maximumScore"), (int, float))]
        decimals = 0
        for band in bands:
            if band["maximumScore"] < band["minimumScore"]:
                errors.append(f"{source_path}: result band {band.get('id')} has maximumScore below minimumScore.")
            for bound in (band["minimumScore"], band["maximumScore"]):
                text = str(bound)
                dot = text.find(".")
                if dot >= 0 and not text.endswith(".0"):
                    decimals = max(decimals, len(text) - dot - 1)
        step = 10.0 ** -decimals
        tolerance = step / 1000
        covered = None
        ordered = sorted(bands, key=lambda b: b["minimumScore"])
        for index, band in enumerate(ordered):
            for earlier in ordered[:index]:
                if band["minimumScore"] <= earlier["maximumScore"] + tolerance and (band.get("id"), earlier.get("id")) not in linked:
                    errors.append(f"{source_path}: result band {band.get('id')} overlaps band {earlier.get('id')} without an escalation linking them.")
            if covered is not None:
                if band["minimumScore"] > covered + step + tolerance:
                    errors.append(f"{source_path}: result bands leave a gap before {band.get('id')} (scores up to {covered} are covered).")
            if covered is None or band["maximumScore"] > covered:
                covered = band["maximumScore"]

def validate_notice_gates(notice: dict, notices_path, documents_by_kind: dict[str, dict], errors: list[str]) -> None:
    label = f"{notices_path}:notice {notice.get('id')!r}"
    start, end = parse_rfc3339(notice.get("effectiveFrom")), parse_rfc3339(notice.get("expiresOn"))
    if start is not None and end is not None and end < start:
        errors.append(f"{label}: expiresOn is before effectiveFrom.")
    kind = notice.get("affectedContentType")
    if kind is not None:
        target = notice.get("affectedContentId")
        if not isinstance(target, str) or not target:
            errors.append(f"{label}: affectedContentId is required when affectedContentType is set.")
        elif target not in documents_by_kind.get(kind, {}):
            errors.append(f"{label}: affectedContentId {target!r} does not match a published {kind}.")


CARE_SETTING_FOLDERS = {"primary-care", "bhsct", "nhsct", "sehsct", "shsct", "whsct"}
CARE_SETTING_DEFAULT = "primary-care"
CONDITION_ID_PATTERN = re.compile(r"^[a-z0-9_-]+$")


def prescribing_folder_errors(path: Path, value: dict, directory: Path, errors: list[str]) -> None:
    """Prescribing pathways live in prescribing/<care-setting>/ and must match their careSetting."""
    relative = path.relative_to(directory).parts
    label = path.relative_to(ROOT).as_posix()
    if len(relative) != 2:
        errors.append(f"{label}: prescribing pathways must sit in a care-setting folder (prescribing/<setting>/).")
        return
    folder = relative[0]
    if folder not in CARE_SETTING_FOLDERS:
        errors.append(f"{label}: unknown care-setting folder {folder!r}.")
    setting = value.get("careSetting", CARE_SETTING_DEFAULT)
    if setting != folder:
        errors.append(f"{label}: careSetting {setting!r} does not match folder {folder!r}.")
    condition_id = value.get("conditionId")
    if condition_id is not None and (not isinstance(condition_id, str) or not CONDITION_ID_PATTERN.match(condition_id)):
        errors.append(f"{label}: conditionId must be a lowercase stable ID.")


def _validate_serious_cautions(value: dict, source_path: Path, errors: list[str]) -> None:
    # The app marks a caution only on an exact match of trimmed text, so an orphan entry would silently mark nothing.
    serious, cautions = value.get("seriousCautions"), value.get("cautions")
    if not isinstance(serious,list) or not isinstance(cautions,list):
        return
    known = {item.strip(JS_WHITESPACE) for item in cautions if isinstance(item,str)}
    for index, item in enumerate(serious):
        if isinstance(item,str) and item.strip(JS_WHITESPACE) not in known:
            errors.append(f"{source_path}:seriousCautions[{index}]: {item!r} does not match any cautions entry.")

def validate_collection(kind: str, settings: dict, known_reference_ids: set[str],
                        known_category_ids: set[str], errors: list[str]) -> dict[str,dict]:
    schema = load_json(settings["schema"],errors)
    if schema is None:
        return {}
    validator = Draft202012Validator(schema,format_checker=FormatChecker())
    directory = settings["directory"]
    recursive = directory.name == "prescribing"
    globber = directory.rglob("*.json") if recursive else directory.glob("*.json")
    paths = sorted(globber, key=lambda item: item.as_posix().casefold())
    if not paths:
        if settings.get("allowEmpty",False):
            return {}
        errors.append(f"No JSON files found in {settings['directory'].relative_to(ROOT)}.")
        return {}
    documents = {}
    for path in paths:
        before = len(errors)
        value = load_json(path,errors)
        if value is None and len(errors) > before:
            continue
        if not isinstance(value, dict):
            errors.append(f"{path}: item must be a JSON object.")
            continue
        if recursive:
            prescribing_folder_errors(path, value, directory, errors)
            prescribing_regimen_errors(path, value, errors)
        item_id = value.get("id")
        if not isinstance(item_id,str) or not item_id:
            errors.append(f"{path}: missing valid id.")
            continue
        if path.stem != item_id:
            errors.append(f"{path}: file name must match id ({item_id}.json); a renamed copy would skip the version-increase check.")
        if item_id in documents:
            errors.append(f"Duplicate {kind} id: {item_id}.")
        documents[item_id] = value
        for validation_error in sorted(validator.iter_errors(value),key=lambda item:[str(part) for part in item.absolute_path]):
            location = ".".join(str(part) for part in validation_error.absolute_path)
            suffix = f":{location}" if location else ""
            errors.append(f"{path}{suffix}: {validation_error.message}")
        validate_date_fields(value,settings["schema"],path,errors)
        validate_text_whitespace(value,path,errors,withdrawn_kind=kind if value.get("status") == "withdrawn" else None)
        if kind == "procedure" and value.get("status") == "draft":
            errors.append(f"{path}: draft procedures must not be published.")
        if kind == "assessment":
            category_ids = value.get("categoryIds",["uncategorised"])
            if category_ids is None:
                category_ids = []
            if not isinstance(category_ids,list) or not all(isinstance(c,str) for c in category_ids):
                errors.append(f"{path}: categoryIds must be a list of strings.")
                unknown = []
            else:
                unknown = sorted(set(category_ids)-known_category_ids)
            if unknown:
                errors.append(f"{path}: unknown category IDs: {', '.join(unknown)}.")
        _validate_attachments(kind,value,path,known_reference_ids,errors)
        _validate_prominent_resources(value,path,errors)
        if kind == "medication":
            _validate_serious_cautions(value,path,errors)
        if kind == "procedure":
            _validate_procedure_step_images(value,path,errors)
        if kind == "scoring-tool":
            _validate_scoring_escalations(value,path,errors)
            _validate_scoring_active_when(value,path,errors)
            _validate_scoring_optional_criteria(value,path,errors)
            validate_result_bands(value,path,errors)
        missing = sorted(document_reference_ids(kind,value)-known_reference_ids)
        if missing:
            errors.append(f"{path}: unknown reference IDs: {', '.join(missing)}.")
    return documents

def validate_assessment_categories(errors: list[str]) -> set[str]:
    document = load_json(ROOT/"categories"/"assessment-categories.json",errors)
    schema = load_json(ROOT/"schema"/"assessment-categories-schema.json",errors)
    if document is None or schema is None:
        return set()
    validator = Draft202012Validator(schema,format_checker=FormatChecker())
    for error in validator.iter_errors(document):
        errors.append(f"assessment categories: {error.message}")
    validate_text_whitespace(document,"assessment categories",errors)
    ids = [item.get("id") for item in document.get("categories",[]) if isinstance(item,dict)]
    if len(ids) != len(set(ids)):
        errors.append("Duplicate assessment category IDs exist.")
    if "uncategorised" not in ids:
        errors.append("Assessment categories must include uncategorised.")
    return {item for item in ids if isinstance(item,str)}

def prescribing_regimen_errors(path: Path, value: dict, errors: list[str]) -> None:
    """Pathway regimens: unique ranks and labels, and an explicit relationship when a choice has several medicines."""
    label = path.relative_to(ROOT).as_posix()
    ranks: dict[int,int] = {}
    labels: dict[str,int] = {}
    for index, regimen in enumerate(value.get("regimens",[])):
        if not isinstance(regimen,dict):
            continue
        rank = regimen.get("rank")
        if isinstance(rank,int) and not isinstance(rank,bool):
            if rank in ranks:
                errors.append(f"{label}: regimens[{index}].rank {rank} is already used by regimens[{ranks[rank]}]; ranks must be unique.")
            else:
                ranks[rank] = index
        text = regimen.get("label")
        if isinstance(text,str) and text.strip():
            key = text.strip()
            if key in labels:
                errors.append(f"{label}: regimens[{index}].label {key!r} duplicates regimens[{labels[key]}]; labels must be unique so medicines link to one choice.")
            else:
                labels[key] = index
        components = regimen.get("components",[])
        for c_index, component in enumerate(components if isinstance(components,list) else []):
            qualifier = component.get("qualifier") if isinstance(component,dict) else None
            if isinstance(qualifier,str) and (not qualifier.strip() or len(qualifier.strip()) > 200):
                errors.append(f"{label}: regimens[{index}].components[{c_index}].qualifier must be 1-200 characters and not whitespace only.")
        if isinstance(components,list) and len(components) > 1 and "relationship" not in regimen:
            errors.append(f"{label}: regimens[{index}] has {len(components)} components and must state relationship (AND or OR) explicitly.")

DOSE_FIELDS = ("dose", "route", "frequency", "duration", "qualifier")
# What JavaScript's String.trim() strips; str.strip() differs (U+FEFF, U+0085, U+001C-001F).
JS_WHITESPACE = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"


def _normalised(value) -> str:
    return "" if value is None else str(value).strip(JS_WHITESPACE).lower()


def dose_differences(pathway: dict, medication_id: str, regimen: dict) -> list[str]:
    """Fields in which a medication regimen disagrees with its pathway choice; mirrors CDM doseMismatches."""
    choice_label = _normalised(regimen.get("prescribingChoiceLabel"))
    found = []
    for choice in pathway.get("regimens",[]):
        if _normalised(choice.get("label")) != choice_label:
            continue
        for component in choice.get("components",[]):
            if component.get("medicationId") != medication_id:
                continue
            # The regimen's population is the choice label.
            fields = [] if _normalised(regimen.get("population")) == choice_label else ["population"]
            fields += [f for f in DOSE_FIELDS if _normalised(regimen.get(f)) != _normalised(component.get(f))]
            if _normalised(regimen.get("ageGroup")) != _normalised(choice.get("ageGroup")):
                fields.append("age group")
            found.append(fields)
    # A regimen matching any component of its medication and choice is in step.
    return min(found, key=len, default=[])


def validate_cross_links(documents_by_kind: dict[str,dict[str,dict]], errors: list[str]) -> None:
    medications = documents_by_kind["medication"]
    prescribing = documents_by_kind["prescribing"]
    pending_backlinks: list[tuple[str,str,str]] = []
    for pathway_id,pathway in prescribing.items():
        for regimen in pathway.get("regimens",[]):
            for component in regimen.get("components",[]):
                medication_id = component.get("medicationId")
                if not medication_id:
                    continue
                medication = medications.get(medication_id)
                if medication is None:
                    errors.append(f"prescribing/{pathway_id}: component medicationId {medication_id!r} does not resolve to medications/{medication_id}.json")
                    continue
                if pathway.get("status") == "active" and medication.get("status") == "withdrawn":
                    errors.append(f"prescribing/{pathway_id}: component medicationId {medication_id!r} is withdrawn but the pathway is active.")
                pending_backlinks.append((medication_id, pathway_id, regimen.get("label")))
    backlinks: set[tuple[str,str,str]] = set()
    for medication_id,medication in medications.items():
        for indication in medication.get("indications",[]):
            for regimen in indication.get("regimens",[]):
                qualifier = regimen.get("qualifier")
                if isinstance(qualifier,str) and (not qualifier.strip() or len(qualifier.strip()) > 200):
                    errors.append(f"medications/{medication_id}: indication regimen qualifier must be 1-200 characters and not whitespace only.")
                pathway_id = regimen.get("prescribingPathwayId")
                choice_label = regimen.get("prescribingChoiceLabel")
                if not pathway_id or not choice_label:
                    errors.append(f"medications/{medication_id}: each indication regimen requires prescribingPathwayId and prescribingChoiceLabel.")
                    continue
                pathway = prescribing.get(pathway_id)
                if pathway is None:
                    errors.append(f"medications/{medication_id}: prescribingPathwayId {pathway_id!r} does not resolve.")
                    continue
                if pathway.get("status") in {"withdrawn","superseded"}:
                    # The app rejects the whole pack for a link to a withdrawn or superseded pathway.
                    errors.append(f"medications/{medication_id}: prescribingPathwayId {pathway_id!r} is {pathway.get('status')}.")
                    continue
                # After the withdrawn/superseded skip, so a retired pathway's doses never block its withdrawal.
                differing = dose_differences(pathway, medication_id, regimen)
                if differing:
                    errors.append(f"medications/{medication_id}: does not match {pathway_id} choice {choice_label!r}: {', '.join(differing)} differ.")
                matches = [choice for choice in pathway.get("regimens",[]) if choice.get("label") == choice_label]
                if not matches:
                    errors.append(f"medications/{medication_id}: prescribingChoiceLabel {choice_label!r} does not exist in {pathway_id}.")
                    continue
                if not any(any(component.get("medicationId") == medication_id for component in choice.get("components",[])) for choice in matches):
                    errors.append(f"medications/{medication_id}: {pathway_id} choice {choice_label!r} does not link back to this medication.")
                    continue
                if not any(choice.get("ageGroup") == regimen.get("ageGroup") for choice in matches):
                    errors.append(f"medications/{medication_id}: ageGroup {regimen.get('ageGroup')!r} does not match {pathway_id} choice {choice_label!r}.")
                backlinks.add((medication_id,pathway_id,choice_label))
    for medication_id,pathway_id,choice_label in pending_backlinks:
        if (medication_id,pathway_id,choice_label) not in backlinks:
            errors.append(f"prescribing/{pathway_id}: component {medication_id!r} in choice {choice_label!r} has no matching indication regimen in medications/{medication_id}.json.")
    # A condition may appear in several care settings, but only once per setting among active pathways.
    seen: dict[tuple[str,str],str] = {}
    for pathway_id,pathway in prescribing.items():
        if pathway.get("status") != "active":
            continue
        key = (pathway.get("conditionId") or pathway_id, pathway.get("careSetting","primary-care"))
        if key in seen:
            errors.append(f"prescribing/{pathway_id}: condition {key[0]!r} in care setting {key[1]!r} is already used by {seen[key]}.")
        else:
            seen[key] = pathway_id

LINE_ENDING_EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".claude", ".agents", ".windsurf"}

def validate_line_endings(errors: list[str]) -> None:
    # The app hashes raw downloaded bytes, while sync_manifest.py hashes
    # LF-normalised text, so a CR byte would make every manifest hash mismatch.
    # Read the committed (index) bytes, not the working tree, so a local autocrlf checkout cannot fail the check.
    listing = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", "*.json"], capture_output=True, check=True).stdout
    for raw in filter(None, listing.split(b"\0")):
        relative = Path(raw.decode("utf-8"))
        if any(part in LINE_ENDING_EXCLUDED_DIRS for part in relative.parts[:-1]):
            continue
        blob = subprocess.run(["git", "-C", str(ROOT), "show", f":{relative.as_posix()}"], capture_output=True, check=True).stdout
        if b"\r" in blob:
            errors.append(f"{relative.as_posix()}: contains a carriage return (CR) byte; JSON files must use LF line endings only.")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref",help="Base Git ref used to enforce content version increases.")
    args = parser.parse_args()
    errors = []
    validate_line_endings(errors)
    known_category_ids = validate_assessment_categories(errors)
    references_document = load_json(ROOT/"references"/"references.json",errors)
    if references_document is None:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    feature_availability = validate_app_feature_availability(errors)
    validate_text_whitespace(references_document,ROOT/"references"/"references.json",errors)
    reference_ids = [item.get("id") for item in references_document.get("references",[]) if isinstance(item,dict)]
    if any(not isinstance(item,str) or not item for item in reference_ids):
        errors.append("Every reference must have a non-empty string id.")
    if len(reference_ids) != len(set(reference_ids)):
        errors.append("Duplicate reference IDs exist.")
    known_reference_ids = {item for item in reference_ids if isinstance(item,str) and item}
    validate_date_fields(references_document,ROOT/"schema"/"reference-schema.json",ROOT/"references"/"references.json",errors)

    documents_by_kind = {}
    for kind,settings in COLLECTIONS.items():
        documents_by_kind[kind] = validate_collection(kind,settings,known_reference_ids,known_category_ids,errors)

    stable_ids = set()
    for documents in documents_by_kind.values():
        stable_ids.update(documents.keys())

    for kind,documents in documents_by_kind.items():
        for item_id,value in documents.items():
            source_path = COLLECTIONS[kind]["directory"]/f"{item_id}.json"
            attachments_by_id = _attachments_by_id(value)
            _validate_inline_tokens(value,source_path,attachments_by_id,stable_ids,errors,allow_image_tokens=(kind == "assessment"))

    validate_cross_links(documents_by_kind,errors)

    notices_path = ROOT/"clinical_notices"/"clinical-notices.json"
    notices_schema_path = ROOT/"schema"/"clinical-notices-schema.json"
    if notices_path.exists() and notices_schema_path.exists():
        notices_document = load_json(notices_path,errors)
        notices_schema = load_json(notices_schema_path,errors)
        if notices_document is not None and notices_schema is not None:
            validator = Draft202012Validator(notices_schema,format_checker=FormatChecker())
            for error in sorted(validator.iter_errors(notices_document),key=lambda item:[str(part) for part in item.absolute_path]):
                location = ".".join(str(part) for part in error.absolute_path)
                suffix = f":{location}" if location else ""
                errors.append(f"{notices_path}{suffix}: {error.message}")
            validate_date_fields(notices_document,notices_schema_path,notices_path,errors)
            validate_text_whitespace(notices_document,notices_path,errors)
            for notice in notices_document.get("notices",[]):
                if isinstance(notice,dict):
                    validate_notice_gates(notice,notices_path,documents_by_kind,errors)
                    _validate_attachments("clinical-notice",notice,notices_path,known_reference_ids,errors)
                    attachments_by_id = _attachments_by_id(notice)
                    _validate_inline_tokens(notice,notices_path,attachments_by_id,stable_ids,errors)

    if args.base_ref:
        changed = changed_files(args.base_ref)
        folder_to_kind = {
            "assessments":"assessment","guidelines":"guideline","procedures":"procedure","scoring_tools":"scoring-tool",
            "blood_panels":"blood-panel","medications":"medication","prescribing":"prescribing",
            "shared_learning":"shared-learning",
        }
        base_manifest = load_json_from_git(args.base_ref,"manifest.json") or {}
        base_files = {(entry["file"].split("/",1)[0],entry["id"]):entry["file"]
                      for entries in base_manifest.values() if isinstance(entries,list)
                      for entry in entries if isinstance(entry,dict) and isinstance(entry.get("id"),str) and isinstance(entry.get("file"),str)}
        for relative_path in sorted(changed):
            folder = relative_path.split("/",1)[0]
            kind = folder_to_kind.get(folder)
            if kind is not None and relative_path.endswith(".json"):
                current_path = ROOT/relative_path
                if current_path.exists():
                    current = load_json(current_path,errors)
                    # Look the predecessor up by id in the base manifest, so a moved file is still compared.
                    base_path = base_files.get((folder,current.get("id") if current else None),relative_path)
                    previous = load_json_from_git(args.base_ref,base_path)
                    if current is not None and previous is not None:
                        field = COLLECTIONS[kind]["versionField"]
                        try:
                            if version_parts(current[field]) <= version_parts(previous[field]):
                                errors.append(f"{relative_path} changed, but {field} was not increased ({previous[field]} -> {current[field]}).")
                        except (KeyError,ValueError) as exc:
                            errors.append(f"{relative_path}: {exc}")

    if errors:
        print("\nClinical content validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        "Clinical content validation passed: "
        f"{len(documents_by_kind['assessment'])} assessments, "
        f"{len(documents_by_kind['guideline'])} guidelines, "
        f"{len(documents_by_kind['procedure'])} procedures, "
        f"{len(documents_by_kind['scoring-tool'])} scoring tools, "
        f"{len(documents_by_kind['blood-panel'])} blood panels, "
        f"{len(documents_by_kind['medication'])} medications, "
        f"{len(documents_by_kind['prescribing'])} prescribing pathways."
    )
    return 0

if __name__ == "__main__":
    sys.exit(main())
