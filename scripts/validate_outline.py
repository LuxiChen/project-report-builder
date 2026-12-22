#!/usr/bin/env python3
"""Validate the single-Markdown input contract for project-report-builder."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
TABLE_BLOCK_RE = re.compile(r"^### 表格附件\s*$\n(.*?)(?=^###\s|^##\s|^#\s|\Z)", re.MULTILINE | re.DOTALL)
LINK_RE = re.compile(r"^\s*-\s*\[([^\]]+)\]\(([^)]+)\)\s*$", re.MULTILINE)
CHAPTER_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)
SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
FRONT_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate 汇报大纲.md and its image references")
    parser.add_argument("outline", help="Path to 汇报大纲.md")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    return parser.parse_args()


def normalize_markdown_path(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and value.endswith(">"):
        value = value[1:-1]
    # Optional Markdown image title: path "title".
    match = re.match(r"^(.*?)(?:\s+[\"'].*[\"'])?$", value)
    return (match.group(1) if match else value).strip()


def main() -> int:
    args = parse_args()
    outline = Path(args.outline).expanduser().resolve()
    errors: list[str] = []
    warnings: list[str] = []

    if not outline.is_file():
        errors.append(f"Outline not found: {outline}")
        return emit(args.json, outline, errors, warnings, [], [], [])

    try:
        text = outline.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        errors.append("Outline must be UTF-8 encoded")
        return emit(args.json, outline, errors, warnings, [], [], [])

    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    front: dict[str, str] = {}
    if not text.startswith("---"):
        errors.append("Missing YAML front matter at the start of the outline")
    else:
        boundary = text.find("\n---", 3)
        if boundary < 0:
            errors.append("YAML front matter is not closed with ---")
        else:
            for line in text[3:boundary].splitlines():
                match = FRONT_KEY_RE.match(line.strip())
                if match:
                    front[match.group(1)] = match.group(2).strip().strip('"\'')

    for required in ("project_name_zh", "phase_zh"):
        if not front.get(required):
            errors.append(f"Missing required front matter field: {required}")

    chapters = [item.strip() for item in CHAPTER_RE.findall(text)]
    sections = [item.strip() for item in SECTION_RE.findall(text)]
    content_chapters = [item for item in chapters if item != "结束页"]
    if not content_chapters:
        errors.append("At least one content chapter (# heading) is required")
    if not sections:
        errors.append("At least one content group (## heading) is required")

    image_entries: list[dict[str, str | bool]] = []
    for alt, raw_path in IMAGE_RE.findall(text):
        path_text = normalize_markdown_path(raw_path)
        is_remote = bool(re.match(r"^(?:https?:|data:)", path_text, re.IGNORECASE))
        resolved = None if is_remote else (outline.parent / path_text).resolve()
        exists = is_remote or bool(resolved and resolved.is_file())
        image_entries.append(
            {
                "alt": alt.strip(),
                "path": path_text,
                "exists": exists,
            }
        )
        if not exists:
            errors.append(f"Missing image: {path_text}")

    table_entries: list[dict[str, str | bool]] = []
    for block in TABLE_BLOCK_RE.findall(text):
        for label, raw_path in LINK_RE.findall(block):
            path_text = normalize_markdown_path(raw_path)
            file_path, _, fragment = path_text.partition("#")
            is_remote = bool(re.match(r"^(?:https?:|data:)", file_path, re.IGNORECASE))
            resolved = None if is_remote else (outline.parent / file_path).resolve()
            exists = is_remote or bool(resolved and resolved.is_file())
            table_entries.append(
                {
                    "label": label.strip(),
                    "path": file_path,
                    "sheet": fragment,
                    "exists": exists,
                }
            )
            if not exists:
                errors.append(f"Missing table attachment: {file_path}")

    if not image_entries:
        warnings.append("No Markdown image references found")
    if "### 核心结论" not in text:
        warnings.append("No 核心结论 block found; owner-facing takeaways will be weak")
    if "【" in text or "】" in text:
        warnings.append("Outline still contains bracketed starter placeholders")

    return emit(args.json, outline, errors, warnings, chapters, sections, image_entries, table_entries)


def emit(
    as_json: bool,
    outline: Path,
    errors: list[str],
    warnings: list[str],
    chapters: list[str],
    sections: list[str],
    images: list[dict[str, str | bool]] | None = None,
    tables: list[dict[str, str | bool]] | None = None,
) -> int:
    result = {
        "outline": str(outline),
        "valid": not errors,
        "chapters": chapters,
        "sections": sections,
        "images": images or [],
        "tables": tables or [],
        "errors": errors,
        "warnings": warnings,
    }
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Outline: {outline}")
        print(f"Valid: {'yes' if not errors else 'no'}")
        print(f"Chapters: {len(chapters)}; sections: {len(sections)}; images: {len(images or [])}; tables: {len(tables or [])}")
        for item in errors:
            print(f"ERROR: {item}")
        for item in warnings:
            print(f"WARNING: {item}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
