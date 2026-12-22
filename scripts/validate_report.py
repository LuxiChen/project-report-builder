#!/usr/bin/env python3
"""Run fast structural checks before any optional browser or model review."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse


class DeckParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_deck = False
        self.deck_depth = 0
        self.slides: list[dict[str, str]] = []
        self.images: list[str] = []
        self.owners = {}
        self.edit_ids = []
        self.review_targets = []
        self.media = []
        self.ids: list[str] = []
        self.targets: list[tuple[str, str]] = []
        self.tables = 0
        self.table_regions = 0
        self.region_depths = []
        self.uncontained_tables = 0

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {key: value or "" for key, value in attrs_list}
        if tag == "div" and attrs.get("id") == "deck":
            self.in_deck = True
            self.deck_depth = 1
        elif self.in_deck and tag == "div":
            self.deck_depth += 1
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("data-chapter-range","data-chapter-target"):
            if key in attrs:
                self.targets.append((key,attrs[key]))
        if attrs.get('data-detail-src') and self.in_deck:
            self.images.append(attrs['data-detail-src'])
            self.owners[attrs['data-detail-src']]=len(self.slides)
        if attrs.get("data-bridge") and tag == "template":
            self.media.append((attrs.get("data-src",""),attrs["data-bridge"]))
        if not self.in_deck:
            return
        classes = set(attrs.get("class", "").split())
        if tag == "section" and "slide" in classes:
            self.slides.append(attrs)
        if attrs.get("data-edit-id"):
            self.edit_ids.append(attrs['data-edit-id'])
        if "data-review-target" in attrs:
            self.review_targets.append((attrs["data-review-target"],attrs.get("href","")))
        for key in ("src","data-full-src","poster","data-src","href","xlink:href"):
            if key in ("href","xlink:href") and tag not in ("image","use"):
                continue
            value=attrs.get(key)
            if value and not value.startswith("#") and tag in ("img","image","video","source","audio","use","a","button"):
                self.images.append(value)
                self.owners[value]=len(self.slides)
        if "data-table-scroll" in attrs:
            self.table_regions += 1
            self.region_depths.append(self.deck_depth)
        if tag == "table":
            self.tables += 1
            if not self.region_depths:
                self.uncontained_tables += 1
        for key in ("data-toc-target",):
            if key in attrs:
                self.targets.append((key, attrs[key]))

    def handle_endtag(self, tag: str) -> None:
        if self.in_deck and tag == "div":
            self.region_depths = [depth for depth in self.region_depths if depth < self.deck_depth]
            self.deck_depth -= 1
            if self.deck_depth == 0:
                self.in_deck = False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate a generated architectural report site")
    parser.add_argument("site", help="Report directory or index.html")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("--skip-node", action="store_true", help="Skip bundled inline-script syntax check")
    return parser.parse_args()


def local_asset(index: Path, src: str) -> Path | None:
    if re.match(r"^(?:https?:|data:|blob:)", src, re.IGNORECASE):
        return None
    parsed = urlparse(src)
    target = unquote(parsed.path).replace("/", str(Path("/")).replace("/", "\\") if sys.platform == "win32" else "/")
    return (index.parent / target).resolve()


def run_node_check(index: Path) -> tuple[bool, str]:
    checker = index.parent / "tools" / "check_inline_scripts.mjs"
    node = shutil.which("node")
    if not checker.is_file():
        return False, "Missing tools/check_inline_scripts.mjs"
    if not node:
        return False, "Node.js is unavailable; inline script syntax was not checked"
    completed = subprocess.run(
        [node, "--experimental-vm-modules", str(checker)],
        cwd=index.parent,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    message = (completed.stdout + completed.stderr).strip()
    return completed.returncode == 0, message


def main() -> int:
    args = parse_args()
    site = Path(args.site).expanduser().resolve()
    index = site / "index.html" if site.is_dir() else site
    errors: list[str] = []
    warnings: list[str] = []
    if not index.is_file():
        errors.append(f"index.html not found: {index}")
        return emit(args.json, index, errors, warnings, {})

    source = index.read_text(encoding="utf-8")
    parser = DeckParser()
    parser.feed(source)
    slide_count = len(parser.slides)
    if slide_count < 2:
        errors.append("Deck must contain at least two slides")
    layouts = Counter(item.get("data-layout", "missing") for item in parser.slides)
    for slide_index, slide in enumerate(parser.slides):
        if not slide.get("aria-label"):
            warnings.append(f"Slide {slide_index + 1} has no aria-label")
        if slide.get("data-layout") == "S22" and slide.get("data-animate") != "image-hero":
            errors.append(f"Rendering slide {slide_index + 1} must use image-hero animation")

    for src in parser.images:
        asset = local_asset(index, src)
        if asset is not None and not asset.is_file():
            errors.append(f"Missing local media on page {parser.owners[src]}: {src}")
    for src,key in parser.media:
        asset=local_asset(index,src)
        if not src or (asset is not None and not asset.is_file()):
            errors.append(f"Missing bridge media {key}: {src}")
    ids=[row.get('data-page-id') for row in parser.slides]
    if len([i for i in ids if i])!=len(set(i for i in ids if i)):
        errors.append("Duplicate page IDs")
    if not all(ids):
        warnings.append("Some slides lack stable page IDs")
    for target,href in parser.review_targets:
        if target not in ids or (href.startswith('?slide=') and href!='?slide='+str(ids.index(target)+1)):
            errors.append(f"Invalid review target: {target} {href}")
    for key,n in Counter(parser.edit_ids).items():
        if n>1:
            warnings.append(f"Repeated edit key ({n} fields): {key}. Verify independent saving.")

    duplicates = [item for item, count in Counter(parser.ids).items() if count > 1]
    if duplicates:
        errors.append("Duplicate element ids: " + ", ".join(sorted(duplicates)))

    for kind, value in parser.targets:
        if kind == "data-chapter-range":
            match = re.fullmatch(r"(\d+)-(\d+)", value)
            if not match:
                errors.append(f"Invalid chapter range: {value}")
                continue
            start, end = map(int, match.groups())
            if start > end or end >= slide_count:
                errors.append(f"Chapter range outside slide count: {value}")
        else:
            try:
                target = int(value)
            except ValueError:
                errors.append(f"Invalid navigation target: {value}")
                continue
            if target < 0 or target >= slide_count:
                errors.append(f"Navigation target outside slide count: {target}")

    if parser.uncontained_tables:
        errors.append("Every native table must be inside a data-table-scroll region")
    if "【" in source[source.find('<div id="deck">') : source.find("Advanced layout library")]:
        warnings.append("The active deck still contains bracketed placeholder text")
    if "file:///" in source or re.search(r"[A-Za-z]:\\", source):
        errors.append("Active HTML contains an absolute local path")

    if not args.skip_node:
        node_ok, node_message = run_node_check(index)
        if not node_ok:
            errors.append(node_message or "Inline script syntax check failed")

    summary = {
        "slides": slide_count,
        "layouts": dict(sorted(layouts.items())),
        "images": len(parser.images),
        "tables": parser.tables,
        "navigationTargets": len(parser.targets),
        "reviewTargets": len(parser.review_targets),
        "linkedMedia": len(parser.media),
    }
    return emit(args.json, index, errors, warnings, summary)


def emit(as_json: bool, index: Path, errors: list[str], warnings: list[str], summary: dict) -> int:
    result = {"index": str(index), "valid": not errors, "summary": summary, "errors": errors, "warnings": warnings}
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Report: {index}")
        print(f"Valid: {'yes' if not errors else 'no'}")
        for item in errors:
            print(f"ERROR: {item}")
        for item in warnings:
            print(f"WARNING: {item}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
