#!/usr/bin/env python3
"""Create a new working copy of the bundled architectural report site."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a fresh project report directory without overwriting existing work."
    )
    parser.add_argument("--output", required=True, help="New output directory")
    parser.add_argument(
        "--outline",
        help="UTF-8 汇报大纲.md to copy into the working directory; omit for the blank starter",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    skill_root = Path(__file__).resolve().parents[1]
    template_site = skill_root / "assets" / "reference-site"
    starter_outline = skill_root / "assets" / "汇报大纲-template.md"
    output = Path(args.output).expanduser().resolve()

    if not template_site.is_dir() or not (template_site / "index.html").is_file():
        print("Bundled reference site is incomplete.", file=sys.stderr)
        return 2
    if output.exists():
        print(f"Refusing to overwrite existing output: {output}", file=sys.stderr)
        return 2

    outline = Path(args.outline).expanduser().resolve() if args.outline else starter_outline
    if not outline.is_file():
        print(f"Outline not found: {outline}", file=sys.stderr)
        return 2

    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(template_site, output)
    shutil.copy2(outline, output / "汇报大纲.md")

    result = {
        "output": str(output),
        "index": str(output / "index.html"),
        "outline": str(output / "汇报大纲.md"),
        "sourceOutline": str(outline),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
