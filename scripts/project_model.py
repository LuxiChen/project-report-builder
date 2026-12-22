#!/usr/bin/env python3
"""Shared parsing and file-inspection helpers for project-report-builder."""

from __future__ import annotations

import ast
import hashlib
import json
import re
import struct
from pathlib import Path
from typing import Any
from xml.etree import ElementTree


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
KEY_VALUE_RE = re.compile(r"^([^：:]+)[：:]\s*(.*)$")
BLOCK_TITLES = {
    "页面设置",
    "大标题",
    "章节要点",
    "核心结论",
    "正文",
    "技术指标",
    "数据",
    "图片",
    "图片说明",
    "单图结论",
    "英文辅助",
    "表格附件",
    "功能交互",
    "设计理念",
    "总平面图和指标",
    "功能分析",
    "章节说明",
}
ASSET_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".svg",
    ".avif",
    ".ai",
    ".pdf",
    ".xlsx",
    ".xls",
    ".csv",
    ".tsv",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if not value:
        return {}
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if lowered in {"null", "none", "~"}:
        return None
    if value.startswith("[") and value.endswith("]"):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            try:
                return ast.literal_eval(value)
            except (ValueError, SyntaxError):
                return value
    if re.fullmatch(r"[-+]?\d+", value):
        try:
            return int(value)
        except ValueError:
            pass
    if re.fullmatch(r"[-+]?(?:\d+\.\d*|\.\d+)", value):
        try:
            return float(value)
        except ValueError:
            pass
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.DOTALL)
    if not match:
        return {}, text

    result: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, result)]
    # Support the documented GCJ-02 polygon in both inline and block-list form.
    def polygon(m):
        rows = [json.loads(row.strip()[1:].strip()) for row in m['rows'].splitlines() if row.strip()]
        if any(len(pair)!=2 or not all(type(v) in (int,float) for v in pair) for pair in rows):
            raise ValueError("site_polygon requires [longitude, latitude] pairs")
        return m['head']+' '+json.dumps(rows)+'\n'
    header = re.sub(r'(?m)^(?P<head>[ \t]*site_polygon:)[ \t]*\n(?P<rows>(?:[ \t]+-[ \t]*\[[^\n]*\][ \t]*(?:\n|$))+)',polygon,match.group(1))
    for source_line in header.splitlines():
        if not source_line.strip() or source_line.lstrip().startswith("#"):
            continue
        indent = len(source_line) - len(source_line.lstrip(" "))
        line = source_line.strip()
        if ":" not in line:
            continue
        key, raw_value = line.split(":", 1)
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        value = parse_scalar(raw_value)
        parent[key.strip()] = value
        if isinstance(value, dict):
            stack.append((indent, value))
    return result, text[match.end() :]


def normalize_markdown_target(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and value.endswith(">"):
        value = value[1:-1]
    match = re.match(r"^(.*?)(?:\s+[\"'].*[\"'])?$", value)
    return (match.group(1) if match else value).strip()


def resolve_target(outline: Path, raw: str) -> tuple[str, Path | None, bool]:
    target = normalize_markdown_target(raw)
    file_target = target.split("#", 1)[0]
    if re.match(r"^(?:https?:|data:)", file_target, re.IGNORECASE):
        return target, None, True
    candidate = Path(file_target)
    if not candidate.is_absolute():
        candidate = outline.parent / candidate
    return target, candidate.resolve(), False


def clean_title(value: str) -> str:
    return re.sub(r"^\d+(?:\.\d+)*\s*", "", value).strip()


def split_bilingual_heading(title: str) -> tuple[str, str]:
    zh, separator, en = title.partition(" / ")
    if separator and re.search(r"[A-Za-z]", en) and not re.search(r"[㐀-鿿]", en):
        return zh.strip(), en.strip()
    return title, ""


def new_group(title: str, *, implicit: bool = False) -> dict[str, Any]:
    return {"title": title.strip(), "implicit": implicit, "blocks": []}


def new_block(title: str, level: int, parent: str | None = None) -> dict[str, Any]:
    return {"title": title.strip(), "level": level, "parent": parent, "lines": []}


def parse_markdown_structure(body: str, outline: Path) -> list[dict[str, Any]]:
    chapters: list[dict[str, Any]] = []
    chapter: dict[str, Any] | None = None
    group: dict[str, Any] | None = None
    block: dict[str, Any] | None = None
    parent_block_title: str | None = None

    for line in body.splitlines():
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if level == 1:
                title, title_en = split_bilingual_heading(title)
                chapter = {"title": title, "titleEn": title_en, "groups": []}
                chapters.append(chapter)
                group = None
                block = None
                parent_block_title = None
                continue
            if chapter is None:
                chapter = {"title": "未命名章节", "groups": []}
                chapters.append(chapter)
            if level == 2 and title not in BLOCK_TITLES:
                title, title_en = split_bilingual_heading(title)
                group = new_group(title)
                group["titleEn"] = title_en
                chapter["groups"].append(group)
                block = None
                parent_block_title = None
                continue
            if group is None or (level == 2 and title in BLOCK_TITLES and not group.get("implicit")):
                group = new_group(chapter["title"], implicit=True)
                chapter["groups"].append(group)
            if level >= 4:
                parent = parent_block_title
            else:
                parent = None
                parent_block_title = title
            block = new_block(title, level, parent)
            group["blocks"].append(block)
            continue

        if chapter is None:
            continue
        if not line.strip() and group is None:
            continue
        if group is None:
            group = new_group(chapter["title"], implicit=True)
            chapter["groups"].append(group)
        if block is None:
            block = new_block("正文", 3)
            group["blocks"].append(block)
        block["lines"].append(line)

    for current_chapter in chapters:
        for current_group in current_chapter["groups"]:
            for current_block in current_group["blocks"]:
                normalize_block(current_block, outline)
    return chapters


def normalize_block(block: dict[str, Any], outline: Path) -> None:
    lines = block.pop("lines")
    bullets: list[str] = []
    directives: dict[str, str] = {}
    images: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    prose: list[str] = []

    for line in lines:
        stripped = line.strip()
        for alt, raw_path in IMAGE_RE.findall(line):
            target, resolved, remote = resolve_target(outline, raw_path)
            images.append(
                {
                    "alt": alt.strip() or Path(target).stem,
                    "target": target,
                    "resolved": str(resolved) if resolved else None,
                    "remote": remote,
                    "exists": remote or bool(resolved and resolved.is_file()),
                }
            )
        line_without_images = IMAGE_RE.sub("", line).strip()
        for label, raw_path in LINK_RE.findall(line_without_images):
            target, resolved, remote = resolve_target(outline, raw_path)
            if Path(target.split("#", 1)[0]).suffix.lower() in ASSET_EXTENSIONS:
                links.append(
                    {
                        "label": label.strip(),
                        "target": target,
                        "resolved": str(resolved) if resolved else None,
                        "remote": remote,
                        "exists": remote or bool(resolved and resolved.is_file()),
                    }
                )
        line_without_links = LINK_RE.sub("", line_without_images).strip()
        if stripped.startswith("-"):
            value = stripped[1:].strip()
            bullets.append(value)
            match = KEY_VALUE_RE.match(value)
            if match:
                directives[match.group(1).strip()] = match.group(2).strip()
        elif line_without_links:
            prose.append(line_without_links)

    block["text"] = "\n".join(prose).strip()
    block["bullets"] = bullets
    block["directives"] = directives
    block["images"] = images
    block["links"] = links


def load_outline(path: Path) -> dict[str, Any]:
    outline = path.expanduser().resolve()
    text = read_text(outline)
    frontmatter, body = parse_frontmatter(text)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"(?m)^> (?:校核备注（不作汇报正文）|核对依据　).*$", "", body)
    return {
        "schemaVersion": 1,
        "outline": str(outline),
        "root": str(outline.parent),
        "project": frontmatter,
        "chapters": parse_markdown_structure(body, outline),
    }


def iter_blocks(model: dict[str, Any]):
    for chapter in model.get("chapters", []):
        for group in chapter.get("groups", []):
            for block in group.get("blocks", []):
                yield chapter, group, block


def block_map(group: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for block in group.get("blocks", []):
        result.setdefault(block["title"], []).append(block)
    return result


def image_size(path: Path) -> tuple[int | None, int | None]:
    suffix = path.suffix.lower()
    try:
        with path.open("rb") as handle:
            head = handle.read(32)
            if suffix == ".png" and head.startswith(b"\x89PNG\r\n\x1a\n"):
                return struct.unpack(">II", head[16:24])
            if suffix == ".gif" and head[:6] in {b"GIF87a", b"GIF89a"}:
                return struct.unpack("<HH", head[6:10])
            if suffix in {".jpg", ".jpeg"}:
                handle.seek(2)
                while True:
                    marker_start = handle.read(1)
                    if not marker_start:
                        break
                    if marker_start != b"\xff":
                        continue
                    marker = handle.read(1)
                    while marker == b"\xff":
                        marker = handle.read(1)
                    if not marker or marker in {b"\xd8", b"\xd9"}:
                        continue
                    length_data = handle.read(2)
                    if len(length_data) != 2:
                        break
                    length = struct.unpack(">H", length_data)[0]
                    if marker[0] in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                        data = handle.read(5)
                        if len(data) == 5:
                            height, width = struct.unpack(">HH", data[1:5])
                            return width, height
                        break
                    handle.seek(max(0, length - 2), 1)
            if suffix == ".webp" and head.startswith(b"RIFF") and head[8:12] == b"WEBP":
                chunk = head[12:16]
                if chunk == b"VP8X" and len(head) >= 30:
                    width = 1 + int.from_bytes(head[24:27], "little")
                    height = 1 + int.from_bytes(head[27:30], "little")
                    return width, height
    except OSError:
        return None, None
    if suffix == ".svg":
        try:
            root = ElementTree.parse(path).getroot()
            width = _svg_number(root.attrib.get("width"))
            height = _svg_number(root.attrib.get("height"))
            if width and height:
                return int(width), int(height)
            view_box = root.attrib.get("viewBox", "").split()
            if len(view_box) == 4:
                return int(float(view_box[2])), int(float(view_box[3]))
        except (OSError, ElementTree.ParseError, ValueError):
            pass
    return None, None


def _svg_number(value: str | None) -> float | None:
    if not value:
        return None
    match = re.match(r"[-+]?\d+(?:\.\d+)?", value)
    return float(match.group(0)) if match else None


def asset_record(entry: dict[str, Any], *, full_hash: bool = False) -> dict[str, Any]:
    record = dict(entry)
    resolved = entry.get("resolved")
    if not resolved or entry.get("remote"):
        record.update({"bytes": None, "width": None, "height": None, "aspect": None, "fingerprint": None})
        return record
    path = Path(resolved)
    if not path.is_file():
        record.update({"bytes": None, "width": None, "height": None, "aspect": None, "fingerprint": None})
        return record
    stat = path.stat()
    width, height = image_size(path) if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"} else (None, None)
    if full_hash:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        fingerprint = digest.hexdigest()
    else:
        fingerprint = f"{stat.st_size}:{stat.st_mtime_ns}"
    record.update(
        {
            "bytes": stat.st_size,
            "width": width,
            "height": height,
            "aspect": round(width / height, 4) if width and height else None,
            "fingerprint": fingerprint,
        }
    )
    return record


def collect_assets(model: dict[str, Any], *, full_hash: bool = False) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    assets: list[dict[str, Any]] = []
    for chapter, group, block in iter_blocks(model):
        for kind in ("images", "links"):
            for entry in block.get(kind, []):
                key = (kind, entry["target"])
                if key in seen:
                    continue
                seen.add(key)
                enriched = asset_record(entry, full_hash=full_hash)
                enriched.update(
                    {
                        "kind": "image" if kind == "images" else "attachment",
                        "chapter": chapter["title"],
                        "group": group["title"],
                        "block": block["title"],
                    }
                )
                assets.append(enriched)
    logo = model.get("project", {}).get("logo")
    if logo:
        target, resolved, remote = resolve_target(Path(model["outline"]), str(logo))
        entry = {
            "label": "project-logo",
            "target": target,
            "resolved": str(resolved) if resolved else None,
            "remote": remote,
            "exists": remote or bool(resolved and resolved.is_file()),
            "kind": "logo",
            "chapter": None,
            "group": None,
            "block": None,
        }
        assets.append(asset_record(entry, full_hash=full_hash))
    return assets
