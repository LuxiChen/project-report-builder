#!/usr/bin/env python3
"""Low-token entrypoint for prepare/build/validate report workflows."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


EXIT_NEEDS_JUDGMENT = 10
EXIT_INVALID_INPUT = 20


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic architectural report pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    prepare = sub.add_parser("prepare", help="Scan inputs and produce plan plus exception queue")
    prepare.add_argument("--outline", required=True)
    prepare.add_argument("--workspace", required=True)
    prepare.add_argument("--content-hash", action="store_true")

    resolve = sub.add_parser("resolve", help="Apply decisions and verified tables to one new plan")
    resolve.add_argument("--plan", type=Path, required=True)
    resolve.add_argument("--output", type=Path, required=True)
    resolve.add_argument("--patch", type=Path, help="Optional bounded decision patch")
    resolve.add_argument("--table", nargs=3, action="append", default=[],
                         metavar=("PAGE_ID", "FILE", "INDEX_OR_ALL"),
                         help="Repeat for different pages. Select a zero-based table or all sections.")

    build = sub.add_parser("build", help="Build and validate a report from an approved plan")
    build.add_argument("--plan", required=True)
    build.add_argument("--output", required=True)
    build.add_argument("--update", action="store_true")
    build.add_argument("--skip-node", action="store_true")

    full = sub.add_parser("full", help="Prepare, stop on exceptions, otherwise build and validate")
    full.add_argument("--outline", required=True)
    full.add_argument("--workspace", required=True)
    full.add_argument("--output", required=True)
    full.add_argument("--content-hash", action="store_true")
    full.add_argument("--update", action="store_true")
    full.add_argument("--skip-node", action="store_true")
    return parser.parse_args()


def run(script: Path, *args: str) -> int:
    completed = subprocess.run([sys.executable, str(script), *args], check=False)
    return completed.returncode


def prepare(outline: Path, workspace: Path, content_hash: bool) -> tuple[int, Path, Path]:
    scripts = Path(__file__).resolve().parent
    workspace.mkdir(parents=True, exist_ok=True)
    scan = workspace / "project-scan.json"
    plan = workspace / "report-plan.json"
    needs_ai = workspace / "needs-ai.json"
    scan_args = [str(outline), "--output", str(scan)]
    if content_hash:
        scan_args.append("--content-hash")
    if run(scripts / "scan_project.py", *scan_args) != 0:
        return EXIT_INVALID_INPUT, plan, needs_ai
    if run(scripts / "plan_pages.py", str(scan), "--plan", str(plan), "--needs-ai", str(needs_ai)) != 0:
        return EXIT_INVALID_INPUT, plan, needs_ai
    exceptions = json.loads(needs_ai.read_text(encoding="utf-8"))
    return (EXIT_NEEDS_JUDGMENT if exceptions.get("count") else 0), plan, needs_ai


def resolve_plan(plan: Path, output: Path, patch: Path | None, tables: list) -> int:
    """Chain the existing validators. Only expose a complete new plan."""
    scripts = Path(__file__).resolve().parent
    steps = []
    if patch:
        steps.append(("apply_plan_patch.py", str(patch)))
    seen = set()
    for page, source, which in tables:
        if page in seen:
            print(f"Duplicate table target {page}. Combine sections and use all.", file=sys.stderr)
            return EXIT_INVALID_INPUT
        seen.add(page)
        selector = ("--all",) if which == "all" else ("--table-index", which)
        steps.append(("attach_table.py", source, "--page-id", page, *selector))
    if not steps or output.exists() or output.suffix.lower() != ".json":
        print("Provide a patch or table and a fresh .json output path.", file=sys.stderr)
        return EXIT_INVALID_INPUT
    output.parent.mkdir(parents=True, exist_ok=True)
    current = plan.resolve()
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        for i, (script, *args) in enumerate(steps):
            candidate = Path(tmp) / f"{i}.json"
            if run(scripts / script, str(current), *args, "--output", str(candidate)):
                return EXIT_INVALID_INPUT
            current = candidate
        with output.open("xb") as dest:
            dest.write(current.read_bytes())
    print(output)
    return 0


def build(plan: Path, output: Path, update: bool, skip_node: bool) -> int:
    scripts = Path(__file__).resolve().parent
    build_args = [str(plan), "--output", str(output)]
    if update:
        build_args.append("--update")
    if run(scripts / "build_report.py", *build_args) != 0:
        return EXIT_INVALID_INPUT
    validate_args = [str(output), "--json"]
    if skip_node:
        validate_args.append("--skip-node")
    return run(scripts / "validate_report.py", *validate_args)


def main() -> int:
    args = parse_args()
    if args.command == "resolve":
        return resolve_plan(args.plan, args.output, args.patch, args.table)
    if args.command == "prepare":
        code, plan, needs_ai = prepare(Path(args.outline).resolve(), Path(args.workspace).resolve(), args.content_hash)
        print(json.dumps({"plan": str(plan), "needsAi": str(needs_ai), "exitCode": code}, ensure_ascii=False))
        return code
    if args.command == "build":
        return build(Path(args.plan).resolve(), Path(args.output).resolve(), args.update, args.skip_node)

    code, plan, needs_ai = prepare(Path(args.outline).resolve(), Path(args.workspace).resolve(), args.content_hash)
    if code != 0:
        print(json.dumps({"plan": str(plan), "needsAi": str(needs_ai), "exitCode": code}, ensure_ascii=False))
        return code
    return build(Path(plan).resolve(), Path(args.output).resolve(), args.update, args.skip_node)


if __name__ == "__main__":
    raise SystemExit(main())
