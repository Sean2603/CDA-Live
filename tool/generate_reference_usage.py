#!/usr/bin/env python3
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tool"))
from emergency_scope import emergency_base

# An emergency revocation changes no citation; the file is left as it is, even if other content cannot be read.
if emergency_base(ROOT):
    print("Emergency revocation: reference-usage.json is not regenerated.")
    raise SystemExit(0)

def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def collect_assessment_references(value):
    result = set(value.get("references", []))
    for section in value.get("sections", []):
        for item in section.get("items", []):
            result.update(item.get("references", []))
            imaging = item.get("imagingGuidance")
            if isinstance(imaging, dict):
                result.update(imaging.get("references", []))
    return result

def attachment_references(document):
    return {a["referenceId"] for a in document.get("attachments", []) if a.get("referenceId")}

registry = load(ROOT / "references" / "references.json")
usage = {reference["id"]: [] for reference in registry["references"]}

def add_usage(reference_id, content_type, item_id, title):
    usage.setdefault(reference_id, []).append({"type":content_type,"id":item_id,"title":title})

for path in sorted((ROOT / "assessments").glob("*.json")):
    document = load(path)
    for reference_id in collect_assessment_references(document) | attachment_references(document):
        add_usage(reference_id,"assessment",document["id"],document["title"])

for path in sorted((ROOT / "guidelines").glob("*.json")):
    document = load(path)
    for reference_id in set(document.get("references", [])) | attachment_references(document):
        add_usage(reference_id,"guideline",document["id"],document["title"])

for folder, content_type in (("scoring_tools","scoring-tool"),("blood_panels","blood-panel")):
    for path in sorted((ROOT / folder).glob("*.json")):
        document = load(path)
        for reference_id in set(document.get("referenceIds", [])) | attachment_references(document):
            add_usage(reference_id,content_type,document["id"],document["title"])

for folder, content_type in (("medications","medication"),("prescribing","prescribing"),("shared_learning","shared-learning"),("procedures","procedure")):
    scan = (ROOT / folder).rglob("*.json") if folder == "prescribing" else (ROOT / folder).glob("*.json")
    for path in sorted(scan):
        document = load(path)
        for reference_id in set(document.get("references", [])) | attachment_references(document):
            add_usage(reference_id,content_type,document["id"],document["title"])

# Notices have no references list: they cite through attachments and images, per notice and at file level.
for path in sorted((ROOT / "clinical_notices").glob("*.json")):
    document = load(path)
    for notice in document.get("notices", []):
        image_ids = {image["referenceId"] for image in notice.get("images", []) if image.get("referenceId")}
        for reference_id in attachment_references(notice) | image_ids:
            add_usage(reference_id,"clinical-notice",notice["id"],notice["title"])
    for reference_id in attachment_references(document):
        add_usage(reference_id,"clinical-notice",path.stem,path.stem)

output = {
    "generated": True,
    "references": [{"referenceId":reference_id,"usedBy":items} for reference_id,items in sorted(usage.items())],
}
path = ROOT / "reference-usage.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Generated {path.name} for {len(usage)} references.")
