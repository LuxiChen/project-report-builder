#!/usr/bin/env python3
"""Low-token entrypoint for prepare/build/validate report workflows."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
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

