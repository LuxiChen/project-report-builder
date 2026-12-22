# Native HTML tables

Use this workflow whenever the outline references an Excel workbook, CSV/TSV file, a table in a PDF, or a raster image whose main content is a table, including a table-dominant image listed under `### 图片`. The goal is an editable, searchable HTML table that preserves the source, not a visual screenshot of the source application.

## Source priority and extraction

Use the most structured source available:

1. Excel, CSV, or TSV: read displayed cell values, number formats, merged ranges, sheet names, and visible notes. Preserve displayed formula results; do not recalculate formulas or change their meaning.
2. PDF: extract text and table structure, then compare against rendered pages where visual grouping matters.
3. Raster table image: transcribe in two passes—first rows, columns, merges, and headings; then exact tokens, numbers, units, punctuation, and notes.

Keep the original attachment unchanged. Do not copy hidden or auxiliary workbook sheets into the report unless the outline identifies them as report content. If a critical technical or financial value is unreadable or conflicting, ask the user; use `待确认` only for noncritical ambiguity that does not change the report structure.

## Semantic markup

- Use `<table>`, `<thead>`, and `<tbody>` rather than positioned text or canvas.
- Add `scope="col"` to column headers and `scope="row"` to row headings.
- Express source merges with `rowspan` and `colspan`; do not duplicate a merged label into every row.
- Wrap the table in a focusable region with `data-table-scroll`, `tabindex="0"`, `role="region"`, and a descriptive `aria-label`.
- Include table header and body cells in the light editor's editable selector. Do not make calculated navigation labels or controls editable.
- Stop a wheel event only when the table can continue scrolling in that exact direction. If the table fits, or the user reaches its top/bottom/left/right edge, let the event bubble to slide navigation. Keep touch gestures inside a genuinely scrollable table region so mobile users can inspect it.

## Column allocation and typography

Use the browser's intrinsic table algorithm across all columns:

```css
.native-table {
  width: 100%;
  min-width: 100%;
  border-collapse: collapse;
  table-layout: auto;
  font-size: clamp(12px, .78vw, 15px);
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}
.native-table col { width: auto; }
.native-table thead th,
.native-table .is-number,
.native-table .is-unit { white-space: nowrap; }
.native-table .is-text,
.native-table .is-note { overflow-wrap: anywhere; }
```

Do not assign separate fixed widths or percentages to the individual `<col>` elements. A global `min-width` may make a dense table wider than a narrow viewport, but every column must still participate in automatic width allocation. Keep short headings, numbers, conditions, and units unbroken. Let long item names, formulas, calculation bases, and notes wrap. For wide financial tables, a slightly larger projector-safe type size such as `clamp(13px, .82vw, 16px)` is appropriate.

On phones, keep readable type and allow horizontal/vertical scrolling within the table shell instead of shrinking the table until the text becomes illegible. Use sticky table headings where they remain stable with rowspan/colspan. On desktop, the shell should fill the available content frame and avoid an unnecessary empty side column.

## Layout choices

- Compact table with six or fewer rows: use a simple native table or a small metric grid.
- Dense technical/economic indicator table: pair a full-height scrollable table with three or four headline metrics only when those metrics are explicitly supplied.
- A table attached to a masterplan stays on that masterplan's right side, below its supplied summary/points (P27). Do not discard it, keep only four KPIs, or split it out without a user request. Headlines may also reuse exact, explicitly labeled `方案值`/`设计值` cells; never substitute a planning-limit column.
- Financial estimate: use one or more titled native tables, preserving section totals and source notes; a compact exact-value summary may accompany the table.
- For an estimate with several verified sections on the same page, `attach_table.py --all` stores them as `page.tables`. Use this only after selecting report-relevant sections in the extraction; do not lose income/return sections by attaching only table zero.
- Multi-sheet workbook: create one titled table per report-relevant sheet or section rather than one compressed mega-table.

Use screenshots only when the source is not truly tabular or reliable transcription is impossible. In that case, retain the image viewer and label the unresolved conversion clearly; never silently substitute guessed data.
