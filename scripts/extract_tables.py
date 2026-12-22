#!/usr/bin/env python3
"""Extract structured CSV/TSV/XLSX/PDF tables without asking a model to transcribe them."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

from project_model import write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract a table attachment to native-table JSON")
    parser.add_argument("source", help="CSV, TSV, XLSX, XLS, or text-based PDF")
    parser.add_argument("--output", required=True)
    parser.add_argument("--sheet", help="Workbook sheet name; defaults to the first visible sheet")
    parser.add_argument("--page", type=int, action="append", help="One-based PDF page; repeat as needed")
    return parser.parse_args()


def text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def csv_tables(path: Path, delimiter: str) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [[item.strip() for item in row] for row in csv.reader(handle, delimiter=delimiter)]
    rows = [row for row in rows if any(cell for cell in row)]
    if not rows:
        return []
    return [{"title": path.stem, "headers": rows[0], "rows": rows[1:], "needsReview": False}]


def excel_display(value: Any, number_format: str) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, (int, float)):
        fmt = number_format or ""
        if "%" in fmt:
            decimals = max((len(match) for match in re.findall(r"0\.(0+)%", fmt)), default=0)
            return f"{value * 100:.{decimals}f}%"
        decimal_match = re.search(r"0\.(0+)", fmt)
        decimals = len(decimal_match.group(1)) if decimal_match else 0
        if "," in fmt:
            return f"{value:,.{decimals}f}"
        if decimal_match:
            return f"{value:.{decimals}f}"
    return text(value)


def xlsx_tables(path: Path, sheet_name: str | None) -> list[dict[str, Any]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError("openpyxl is required for Excel extraction") from exc
    workbook = load_workbook(path, data_only=True, read_only=False)
    sheets = [workbook[sheet_name]] if sheet_name else [sheet for sheet in workbook.worksheets if sheet.sheet_state == "visible"]
    if not sheets:
        return []
    result = []
    for sheet in sheets[:1] if sheet_name is None else sheets:
        merged_top_left: dict[tuple[int, int], tuple[int, int]] = {}
        covered: set[tuple[int, int]] = set()
        for merged in sheet.merged_cells.ranges:
            min_col, min_row, max_col, max_row = merged.bounds
            merged_top_left[(min_row, min_col)] = (max_row - min_row + 1, max_col - min_col + 1)
            for row in range(min_row, max_row + 1):
                for col in range(min_col, max_col + 1):
                    if (row, col) != (min_row, min_col):
                        covered.add((row, col))
        raw_rows: list[list[dict[str, Any]]] = []
        for row_index in range(1, sheet.max_row + 1):
            rendered_row: list[dict[str, Any]] = []
            for col_index in range(1, sheet.max_column + 1):
                if (row_index, col_index) in covered:
                    continue
                cell = sheet.cell(row=row_index, column=col_index)
                row_span, col_span = merged_top_left.get((row_index, col_index), (1, 1))
                rendered_row.append(
                    {
                        "value": excel_display(cell.value, cell.number_format),
                        "rowspan": row_span,
                        "colspan": col_span,
                    }
                )
            if any(item["value"] for item in rendered_row):
                raw_rows.append(rendered_row)
        if raw_rows:
            result.append(
                {
                    "title": sheet.title,
                    "headers": raw_rows[0],
                    "rows": raw_rows[1:],
                    "needsReview": True,
                    "reviewReason": "Compare displayed values, merged headings, totals, units, and notes against the workbook.",
                }
            )
    return result


def pdf_tables(path: Path, pages: list[int] | None) -> list[dict[str, Any]]:
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("pdfplumber is required for PDF table extraction") from exc
    result = []
    with pdfplumber.open(path) as pdf:
        selected = pages or list(range(1, len(pdf.pages) + 1))
        for page_number in selected:
            if page_number < 1 or page_number > len(pdf.pages):
                raise RuntimeError(f"PDF page outside range: {page_number}")
            for index, table in enumerate(pdf.pages[page_number - 1].extract_tables() or [], 1):
                rows = [[text(cell).strip() for cell in row] for row in table if row]
                rows = [row for row in rows if any(row)]
                if rows:
                    result.append(
                        {
                            "title": f"第 {page_number} 页表格 {index}",
                            "headers": rows[0],
                            "rows": rows[1:],
                            "needsReview": True,
                            "reviewReason": "PDF extraction is structural assistance; compare every value and merge against the rendered source page.",
                        }
                    )
    return result


def main() -> int:
    args = parse_args()
    source = Path(args.source).expanduser().resolve()
    if not source.is_file():
        print(f"Table source not found: {source}", file=sys.stderr)
        return 2
    suffix = source.suffix.lower()
    try:
        if suffix == ".csv":
            tables = csv_tables(source, ",")
        elif suffix == ".tsv":
            tables = csv_tables(source, "\t")
        elif suffix == ".xlsx":
            tables = xlsx_tables(source, args.sheet)
        elif suffix == ".xls":
            raise RuntimeError("Legacy .xls must be converted to .xlsx or CSV before deterministic extraction")
        elif suffix == ".pdf":
            tables = pdf_tables(source, args.page)
        else:
            raise RuntimeError("Raster table extraction requires OCR/visual verification and is not handled by this deterministic script")
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 2
    result = {"schemaVersion": 1, "source": str(source), "tables": tables, "empty": not tables}
    write_json(Path(args.output).expanduser().resolve(), result)
    print(json.dumps({"tables": len(tables), "needsReview": sum(1 for item in tables if item.get("needsReview"))}, ensure_ascii=False))
    return 0 if tables else 1


if __name__ == "__main__":
    raise SystemExit(main())

