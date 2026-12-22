# Deterministic-first report pipeline

Use this pipeline for a new report, repeatable batch generation, or a verified generated copy after revision preflight. The scripts never call an AI API. Codex handles only the explicit exception file.

## Artifacts

| File | Purpose | Model access |
|---|---|---|
| `project-scan.json` | Normalized outline, hierarchy, asset paths, dimensions, fingerprints, and diagnostics | Read summary and only relevant groups |
| `report-plan.json` | Page types, order, content bindings, navigation, deterministic layout settings | Primary build input |
| `needs-ai.json` | Small queue of decisions that rules cannot make safely | Read in full when nonempty |
| `plan-patch.json` | Page-ID-keyed decisions returned by Codex or the user | Must not contain technical values |
| `build-state.json` | Built page count and copied-asset summary | Read for delivery/debugging only |

Do not send the generated `index.html`, unchanged CSS/JavaScript, or the whole image folder back through the model. Inspect a full HTML file only when the reported defect concerns shared runtime code and cannot be localized by search.

## Prepare

For a new report use one UTF-8 `汇报大纲.md`. Resolve image and logo references from its directory. The starter is `assets/汇报大纲-template.md` and the filled sample is `assets/汇报大纲-example.md`. Preserve originals. Run from the installed skill directory using the OS launcher and absolute paths:

```powershell
python scripts/validate_outline.py "../project/汇报大纲.md"
python scripts/report_pipeline.py prepare `
  --outline "../project/汇报大纲.md" `
  --workspace "../project/report-build"
```

The default fingerprint uses file size and modification time. Add `--content-hash` only when identical filenames and timestamps make stale derived assets a realistic risk.

Exit codes:

- `0`: plan is deterministic and ready to build.
- `10`: `needs-ai.json` contains bounded visual or semantic decisions.
- `20`: the outline cannot be planned safely because required project identity or structure is invalid.

Missing referenced assets remain visible in `project-scan.json`. Continue with a placeholder only when the missing item is noncritical. A missing or conflicting technical/financial source requires user resolution.

## Exception handling

Common one-time exceptions are:

- missing chapter translations (`body-heading-translation`). Patch `chapterEn` on the listed page to apply the translation across the chapter’s body pages;
- map SITE geometry when no coordinate-aligned `map.site_polygon` exists (`decisionOwner: user`; never infer it from a screenshot);
- concept or design-thinking text placement when no verified safe area exists;
- selecting three or four case images from a larger unranked set;
- matching vector-authored functional zones to semantic functions and detail images.
- binding a rendering's missing conclusion / VIEW / FOCUS to its own image (`render-copy`);
- converting a supplied masterplan index image/PDF to verified native data (`masterplan-table`; attach through `attach_table.py`, not a model plan patch).

Resolve `decisionOwner: user` items only from user-supplied coordinates or authoritative data. For `decisionOwner: model`, read only the affected outline group and input paths listed in `needs-ai.json`. Use thumbnails or a contact sheet when several candidates must be compared. Return one compact JSON file:

```json
{
  "pages": {
    "page-0123456789": {
      "settings": {
        "safeArea": {"left": "5vw", "top": "14vh", "width": "38vw", "height": "52vh"},
        "textAnchor": "left-bottom"
      }
    }
  }
}
```

The patch tool rejects `project`, `metrics`, `table`, `tables`, and `attachments`. Technical and financial values must come from the outline or deterministic extraction, never from a model patch.

## Tables

Extract structured sources locally:

```powershell
python scripts/extract_tables.py "指标.xlsx" --sheet "方案一" --output table.json
python scripts/extract_tables.py "方案估算.pdf" --page 1 --output estimate.json
```

CSV/TSV extraction is deterministic. XLSX preserves displayed values and merged ranges but still needs a source comparison. Text-based PDF extraction is assistance, not authority; compare every heading, value, unit, total, and note with the rendered source. Raster tables require OCR or visual transcription and verification. Never silently guess an unreadable value.

## Resolve once

Paths below are relative to the prepare workspace for illustration. Pass absolute project paths from the skill directory. Pass only verified extractions. After a successful prepare with no decisions or tables, build directly from `report-plan.json`. Otherwise create one new plan with all applicable decisions. Example using both a patch and a table (replace the page ID with the actual target):

~~~powershell
python scripts/report_pipeline.py resolve --plan report-plan.json --patch plan-patch.json --table page-0123456789 table.json 0 --output report-plan.approved.json
~~~

Omit unused options. Repeat `--table PAGE_ID JSON INDEX` for distinct pages. Use a zero-based index, or `all` for verified sections of one finance/native-table page. A masterplan keeps its table on the drawing page. The resolver chains `apply_plan_patch.py` and `attach_table.py` in order. With individual tools always pass the previous output into the next command. Stop on errors. Confirm the final plan resolves each exception and contains all intended tables, then build **that file**.

## Build and validate

```powershell
python scripts/report_pipeline.py build `
  --plan report-plan.approved.json `
  --output "../project/项目名称-建筑方案汇报网页"
```

Never modify `assets/reference-site` while producing a project. Use `--update` only when the destination is already a plan-managed build and regeneration is intended. The compiler copies used local assets into `images/project/`, regenerates contents and chapter targets, and binds `report_templates.py` to the current bundled runtime. Updates refresh CSS/JS from the skill rather than inheriting stale code from an old output. Keep plan-managed content decisions in the plan; use legacy Update Mode for hand-authored reports.

The build runs structural validation. Browser review is then limited to:

- one representative page from each used layout;
- every page listed in the prior exception queue;
- pages named by an actual validation failure;
- desktop 16:9, phone portrait, and phone landscape.

Do not invent broad checks for scenarios unsupported by the supplied content.

## Update mode

Follow [改稿与交付复核](revision-workflow.md). Start with the saved site. A stale or partial plan is insufficient to regenerate it. Prepare or build candidates in a new workspace and output directory, preserving the previous baseline. Existing builds without verified hashes, with modified media, changed page IDs or saved user edits are protected from in-place compilation. Resolve legitimate structural changes in a copy. Use existing page IDs and keep chapter, field and image bindings stable. Synchronize the canonical outline and validate it against the final deck.
