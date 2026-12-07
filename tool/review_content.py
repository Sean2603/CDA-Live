#!/usr/bin/env python3
# Review helper for blood panels and assessments. Paths are relative to the repo root, so it runs from any directory.
import json
import sys
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
REVIEWED_DIRS = ['blood_panels', 'assessments']


def review_blood_panels_and_assessments():
    issues = {
        'duplicates': [],
        'json_errors': [],
        'missing_fields': [],
        'improvements': [],
        'title_analysis': defaultdict(list)
    }

    all_items = {}

    for dir_name in REVIEWED_DIRS:
        for fp in sorted((ROOT / dir_name).glob('*.json')):
            rel = fp.relative_to(ROOT).as_posix()
            try:
                with open(fp, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                all_items[rel] = data

                # Check required fields
                required = ['id', 'title', 'version']
                for field in required:
                    if field not in data:
                        issues['missing_fields'].append(f"{rel}: missing '{field}'")

                # Track title
                if 'title' in data:
                    issues['title_analysis'][data['title']].append(rel)

            except json.JSONDecodeError as e:
                issues['json_errors'].append(f"{rel}: {str(e)}")

    # Find duplicate titles
    for title, files in issues['title_analysis'].items():
        if len(files) > 1:
            issues['duplicates'].append(f"Title '{title}' appears in: {', '.join(files)}")

    # Analyze content
    for path, data in all_items.items():
        name = Path(path).name
        # Check for empty descriptions/text
        if 'description' in data and not data['description']:
            issues['improvements'].append(f"{name}: empty description")

        # Check for minimal content
        if 'content' in data:
            content_str = json.dumps(data['content'])
            if len(content_str) < 100:
                issues['improvements'].append(f"{name}: very short content")

        # Check if sections exist but are empty
        for key in ['symptoms', 'signs', 'results', 'content']:
            if key in data and isinstance(data[key], (list, dict)):
                if not data[key]:
                    issues['improvements'].append(f"{name}: empty '{key}' field")

    return issues


def count_reviewed_files():
    return sum(len(list((ROOT / dir_name).glob('*.json'))) for dir_name in REVIEWED_DIRS)


if __name__ == '__main__':
    if count_reviewed_files() == 0:
        print(f"ERROR: no JSON files found in {', '.join(REVIEWED_DIRS)} under {ROOT}", file=sys.stderr)
        sys.exit(1)

    issues = review_blood_panels_and_assessments()

    print("=" * 60)
    print("CONTENT REVIEW: Blood Panels & Assessments")
    print("=" * 60)

    if issues['json_errors']:
        print("\nJSON ERRORS:")
        for err in issues['json_errors']:
            print(f"  - {err}")

    if issues['missing_fields']:
        print("\nMISSING FIELDS:")
        for err in issues['missing_fields']:
            print(f"  - {err}")

    if issues['duplicates']:
        print("\nDUPLICATE TITLES:")
        for dup in issues['duplicates']:
            print(f"  - {dup}")

    if issues['improvements']:
        print("\nPOTENTIAL IMPROVEMENTS:")
        for imp in sorted(set(issues['improvements'])):
            print(f"  - {imp}")

    if not any(issues.values()):
        print("\nAll items passed basic checks!")

    # Summary stats
    print("\n" + "=" * 60)
    print(f"Total Issues Found: {sum(len(v) if isinstance(v, list) else len(v) for v in issues.values() if v)}")
