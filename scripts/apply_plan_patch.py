#!/usr/bin/env python3
"""Apply a bounded model/user decision patch to report-plan.json without touching facts."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

from project_model import write_json


PROTECTED_FIELDS = {"metrics", "table", "tables", "project", "attachments"}
ALLOWED_FIELDS = {
    "type",
    "layout",
    "title",
    "titleEn",
    "chapterEn",
    "sectionEn",
    "view",
    "focus",
    "points",
    "cards",
    "conclusion",
    "body",
    "images",
    "settings",
    "zones",
    "tableRef",
    "diagnostics",
}
ALLOWED_PAGE_TYPES = {
    "cover", "contents", "map", "analysis", "grid", "vision3", "vision4", "concept",
    "design-thinking", "render", "case-study", "planning", "masterplan", "native-table",
    "function-zones", "comparison", "finance", "closing",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply pageId-keyed decisions to report-plan.json")
    parser.add_argument("plan", help="Existing report-plan.json")
    parser.add_argument("patch", help="JSON object with a pages mapping keyed by pageId")
    parser.add_argument("--output", required=True, help="Patched report-plan.json")
    return parser.parse_args()


def deep_merge(target: dict[str, Any], patch: dict[str, Any]) -> None:
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            deep_merge(target[key], value)
        else:
            target[key] = deepcopy(value)


def main() -> int:
    args = parse_args()
    plan_path = Path(args.plan).expanduser().resolve()
    patch_path = Path(args.patch).expanduser().resolve()
    if not plan_path.is_file() or not patch_path.is_file():
        print("Plan or patch file not found", file=sys.stderr)
        return 2
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    patch = json.loads(patch_path.read_text(encoding="utf-8"))
    page_patches = patch.get("pages")
    if not isinstance(page_patches, dict):
        print("Patch must contain an object named pages", file=sys.stderr)
        return 2
    page_index = {page["id"]: page for page in plan.get("pages", [])}
    errors: list[str] = []
    applied = 0
    for page_id, changes in page_patches.items():
        if page_id not in page_index:
            errors.append(f"Unknown pageId: {page_id}")
            continue
        if not isinstance(changes, dict):
            errors.append(f"Patch for {page_id} must be an object")
            continue
        forbidden = set(changes) & PROTECTED_FIELDS
        unknown = set(changes) - ALLOWED_FIELDS - PROTECTED_FIELDS
        if forbidden:
            errors.append(f"Protected factual fields cannot be patched for {page_id}: {sorted(forbidden)}")
            continue
        if unknown:
            errors.append(f"Unsupported patch fields for {page_id}: {sorted(unknown)}")
            continue
        if "type" in changes and changes["type"] not in ALLOWED_PAGE_TYPES:
            errors.append(f"Unsupported page type for {page_id}: {changes['type']}")
            continue
        page = page_index[page_id]
        deep_merge(page, changes)
        for field in ("chapterEn", "sectionEn"):
            if field not in changes:
                continue
            for related in page_index.values():
                if related["type"] == "render" or related.get("chapter") != page.get("chapter"):
                    continue
                if field == "chapterEn" or related.get("group") == page.get("group"):
                    related[field] = changes[field]
        applied += 1
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 2
    plan.setdefault("patchHistory", []).append({"source": str(patch_path), "pages": applied})
    write_json(Path(args.output).expanduser().resolve(), plan)
    print(f"Applied {applied} page patches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
