#!/usr/bin/env python3
"""Normalize one 汇报大纲.md and inventory only its referenced assets."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from project_model import collect_assets, load_outline, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a compact project-scan.json for deterministic report planning."
    )
    parser.add_argument("outline", help="Path to UTF-8 汇报大纲.md")
    parser.add_argument("--output", required=True, help="Output project-scan.json")
    parser.add_argument(
        "--content-hash",
        action="store_true",
        help="Hash full asset contents; default fingerprints use size and mtime for speed.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    outline = Path(args.outline).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    if not outline.is_file():
        print(f"Outline not found: {outline}", file=sys.stderr)
        return 2

    model = load_outline(outline)
    assets = collect_assets(model, full_hash=args.content_hash)
    errors: list[str] = []
    warnings: list[str] = []
    fatal_errors: list[str] = []
    project = model.get("project", {})
    if not project.get("project_name_zh"):
        fatal_errors.append("Missing required project_name_zh in YAML front matter")
    if not project.get("phase_zh"):
        fatal_errors.append("Missing required phase_zh in YAML front matter")
    if not model.get("chapters"):
        fatal_errors.append("No # chapter headings found")
    for asset in assets:
        if not asset.get("exists"):
            if asset.get("kind") == "logo":
                warnings.append(f"Missing project logo; bundled fallback will be used: {asset['target']}")
            else:
                errors.append(f"Missing referenced asset: {asset['target']}")
    if not assets:
        warnings.append("No local images or table attachments were referenced")

    model["assets"] = assets
    model["diagnostics"] = {"fatalErrors": fatal_errors, "errors": errors, "warnings": warnings}
    model["summary"] = {
        "chapters": len(model.get("chapters", [])),
        "groups": sum(len(item.get("groups", [])) for item in model.get("chapters", [])),
        "assets": len(assets),
        "missingAssets": sum(1 for item in assets if not item.get("exists")),
    }
    write_json(output, model)
    print(output)
    return 1 if fatal_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
