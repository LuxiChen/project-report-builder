#!/usr/bin/env python3
"""Attach locally extracted table data to one planned page."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from project_model import write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Attach extracted native-table JSON to a report page")
    parser.add_argument("plan")
    parser.add_argument("table_json")
    parser.add_argument("--page-id", required=True)
    parser.add_argument("--table-index", type=int, default=0)
    parser.add_argument('--all', action='store_true', help='Attach all verified report-relevant sections from this extraction')
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    plan_path = Path(args.plan).expanduser().resolve()
    table_path = Path(args.table_json).expanduser().resolve()
    if not plan_path.is_file() or not table_path.is_file():
        print("Plan or table JSON not found", file=sys.stderr)
        return 2
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    extracted = json.loads(table_path.read_text(encoding="utf-8"))
    tables = extracted.get("tables") or []
    if not isinstance(tables, list) or not tables or not all(isinstance(t, dict) for t in tables):
        print("Expected a non-empty list of extracted tables", file=sys.stderr)
        return 2
    if args.table_index < 0 or args.table_index >= len(tables):
        print("Table index outside extracted table count", file=sys.stderr)
        return 2
    page = next((item for item in plan.get("pages", []) if item.get("id") == args.page_id), None)
    if page is None:
        print(f"Unknown pageId: {args.page_id}", file=sys.stderr)
        return 2
    if page.get("type") not in {"finance", "native-table", "planning", "masterplan"}:
        print(f"Page type does not accept a native table: {page.get('type')}", file=sys.stderr)
        return 2
    if args.all:
        if page.get('type') not in {'finance', 'native-table'}:
            print('Use --table-index for a combined diagram/table page; --all is for finance or native-table pages.', file=sys.stderr)
            return 2
        page['tables']=tables
        page.pop('table',None)
    else:
        page["table"] = tables[args.table_index]
        page.pop('tables',None)
    page["tableSource"] = extracted.get("source")
    write_json(Path(args.output).expanduser().resolve(), plan)
    print(f"Attached {'all sections' if args.all else args.table_index} to {args.page_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
