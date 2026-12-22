---
name: project-report-builder
description: Build, revise or synchronize an architectural report website and its outline from one 汇报大纲.md and referenced assets, using a deterministic Python pipeline plus the bundled Swiss International Style deck. Use for dynamic architectural report chapters, native tables, editable/presentation modes, responsive viewing, compressed standalone export, lean handoff ZIPs, or editable text PDF export (可编辑文字 PDF、矢量文字、PDF 局部换页). Do not use for unrelated websites or to invent design facts.
---

# Project Report Builder

Create a project-specific report from the bundled visual system while letting the supplied outline determine chapter names, order, page count, text, and image assignments. Treat the reference site as a layout library, not project content. Prefer deterministic scripts; use model judgment only for exceptions that rules cannot resolve safely.

## Local setup

For installation follow [INSTALL.md](INSTALL.md) using the OS launcher before assuming that any developer tools exist. When running Python commands in this skill and its references, replace the leading `python` or `python -B` with `.\run.cmd` on Windows or `sh run.sh` on macOS/Linux. Run from the installed skill directory and pass absolute project paths. The launcher selects the isolated interpreter and Node runtime without modifying system PATH. Use it for every new shell, including checks and updates.

At session start before using this skill, invoke `.\run.cmd manage.py auto-update` or `sh run.sh manage.py auto-update` unless offline, network use is disallowed or REPORT_SKILL_NO_AUTO_UPDATE=1. Managed installations check at most once per day. Reread SKILL.md if changed. Continue with the verified local installation if update is unavailable. Keep all project materials outside the skill repository. Never upload them with an update. Only push when the owner requests it.

## Inputs

Require one UTF-8 `汇报大纲.md`. Resolve every relative image and logo path from the outline's directory. The user does not need to provide any other Markdown file.

- If the user needs a starter, copy `assets/汇报大纲-template.md`; `assets/汇报大纲-example.md` is a filled example.
- For a new build or a verified plan-based build, read [references/deterministic-pipeline.md](references/deterministic-pipeline.md) and run its prepare gate before reading or editing HTML.
- Read [references/outline-schema.md](references/outline-schema.md) when authoring, normalizing, or diagnosing the outline.
- Read [references/layout-system.md](references/layout-system.md) only when choosing a layout, resolving a visual exception, or modifying shared presentation behavior.
- When the outline references Excel/CSV files, PDFs, or raster images that contain tables, read [references/native-tables.md](references/native-tables.md) before extracting them or laying them out.
- Read [references/qa-checklist.md](references/qa-checklist.md) before final delivery.

## Select the task first

- Existing report or outline-only synchronization → start in [Update Mode](#update-mode). Existing custom pages require a preflight even if report-plan.json exists.
- First build from a supplied outline → follow the build workflow. For a review index before the contents, aligned drawing comparisons, analysis layers or subdivision plans, read [outline-schema.md](references/outline-schema.md#architectural-analysis).
- For export alone, use the saved editable site directly. Check outline consistency before editable handoff. Do not rebuild to export.

## 可编辑文字 PDF

导出 PDF 时直接读取已保存的汇报网页，无需大纲或重新构建。按 [导出与验收说明](references/editable-pdf.md) 运行 `scripts/export_editable_pdf.py`。默认 16:9 满版，保留原图清晰度和可选择、搜索、复制的网页文字，交通流线展开，分析图显示定稿。仅在明确要求时导出 A3。禁止整页截图代替文字版。只换改动页时先核对页序，再用 `--base-pdf` 和 `--pages` 生成新副本。验收文字提取和实际画面后交付。

## 分析图动效

- 遇到分层分析、结构分区、交通流线、分户、分期或材料标注时，按 [分析图脚本与参数](references/diagram-motion.md) 选择版式。仅应用到指定分析图组。保留已有页面的定制交互、附图和坐标，不将分析动效应用到效果图。
- 先用原 prepare 流程自动拆图、校验并复用工作目录下的 diagram-cache。仅对异常项查阅对应源图和图层清单。用脚本核对首帧、最终状态和控件。禁止向模型批量发送原图、SVG 路径或整份网页。
- 图层或分区存疑时保留静态原图，核对后再按真实路径和阶段制作。不要猜测空间关系或工期。

## New build workflow

1. Preserve the source outline and assets. Validate the outline, then run `scripts/report_pipeline.py prepare`. It produces compact scan, plan, and exception files without calling an AI API.
2. When the prepare command exits `0`, build directly. When it exits `10`, inspect only `needs-ai.json` and honor each `decisionOwner`: request authoritative user data for user-owned items, and inspect only the affected groups/images for model-owned items. Batch resolved decisions into one `plan-patch.json`; do not rewrite HTML. Exit `20` means the outline structure or required project identity must be fixed before building.
3. Apply the bounded patch with `scripts/apply_plan_patch.py`. Never patch project identity, technical metrics, financial tables, or source attachments through model output.
4. Convert Excel/CSV or text-based PDF attachments with `scripts/extract_tables.py` and attach verified data with `scripts/attach_table.py`. Raster/OCR results require value-by-value verification. Never guess technical or financial data.
5. Compile with `scripts/report_pipeline.py build`. The builder copies used assets, regenerates slides, contents, chapter ranges, numbering, and project identity using the current bundled runtime. During project generation, never edit `assets/reference-site` or overwrite a non-plan-managed output. Skill maintenance may update the shared shell deliberately.
6. Run the structural validator first. Use browser visual QA only for representative used layouts, exception pages, and actual failures at desktop 16:9, phone portrait, and phone landscape. Read [references/qa-checklist.md](references/qa-checklist.md) before delivery.

The presence of a plan alone never authorizes replacement of an existing report.


## 压缩外发和协作交接

已有可编辑网页时，以最新版 index.html 为准。外发用现稿直接导出。交接先核对大纲及图件，确认引用的视频原片、图层和数据附件齐备。

~~~powershell
python scripts/package_report.py export --site "<可编辑网页目录>" --output "<外发版.html>"
python scripts/package_report.py pack --site "<可编辑网页目录>" --outline "<汇报大纲.md>" --project-root "<项目根目录>" --output "<交接包.zip>"
~~~

- 需要 Python 3.10 及以上和 Pillow。默认将外发图片压为最长边 3200 像素、WebP 质量 91。动画、SVG 矢量及已保存文案随网页保留。可编辑版使用原尺寸文件。
- 交接包按网页和大纲正文的实际引用取材，忽略 HTML 注释中的历史资料，合并逐字节相同的原图副本。图纸或 Excel 在正文之外另有当前用途时，用重复的 --source 选项指定单个文件。最新稿中用于对比的原方案画面按网页引用保留。
- pack 会生成同版外发 HTML、相对路径大纲、AI 修改说明和可移植导出脚本。用 --dry-run 核对文件数量和大纲页数提示。大纲的页序与现稿有出入时，先同步拟交付的大纲。生成后，从新解压目录检查代表页、编辑模式及关键交互，并单独打开外发版。

## Content and Layout Decisions

- Prefer one dominant message per slide. Put the conclusion before explanatory detail. Let the Python planner handle ordinary pagination and layout selection; intervene only when `needs-ai.json` identifies a real ambiguity or the user requests a custom composition.
- Use the approved visual system in `assets/reference-site`, compiled by `scripts/report_templates.py`; Python is a content-binding mechanism, not a simplified alternative design. Read the parity contract in `references/layout-system.md` when changing a fixed page type.
- Use a compact two-line, left-aligned header on body pages, the design team introduction and contents. Put the bilingual chapter or section label on the first line, separated by ` / `, and the Chinese page title on the second. See the [heading schema](references/outline-schema.md#markdown-hierarchy).
- Rendering pages retain the black stage, image/title/conclusion hierarchy and two `VIEW` / `FOCUS` fields. S22 uses its own image captions and chrome. Bind each image's own text, never repeat a whole caption block across all images. Use left/right composition for squarer renders and a compact bottom text band for wide renders.
- Masterplans retain the P27 composition: drawing on the left; supplied key points, headline values and the complete native economic/technical table on the right, on the same slide. Do not drop the full table or split it into a separate page merely because the renderer is deterministic.
- When a masterplan has four headline KPIs, keep them in a **2-column × 2-row grid** on desktop, phone portrait and phone landscape. This constraint also applies to project-specific CSS, responsive overrides and postprocessing: do not change the KPIs into a four-column row to save space. Adapt spacing, type size or the table's scroll region instead; ask the user before changing the approved KPI arrangement.
- Design-thinking pages follow P13–P15: a complete centered source image with the blue display title and one conclusion in the verified upper text area. Single-image analysis (`单图分析` / `分析图`) follows P22: large contained drawing on the left, conclusion at the lower right. Vision (`三项愿景` / `四项愿景`) follows P18, with paper-toned background and independently animated captions and images.
- Use native HTML for technical indicators, economic indicators, schedules, and financial estimates when the supplied spreadsheet or table image/PDF is legible. Let every column participate in intrinsic width allocation; keep compact data cells unbroken, let narrative cells wrap, and place dense tables in their own accessible scroll region on narrow screens.
- Use the advanced patterns in `references/layout-system.md` for design-thinking overlays, case studies, planning constraints, facade functional interaction, equalized scheme comparison, and financial estimates when the supplied content matches them.
- `上位规划` and `规划条件` are aliases for the same `planning` / `S25` template (P19): planning drawing, headline control values, and requirements. Recognize both explicit layout names and subject headings; do not route one alias to ordinary analysis.
- If a mobile landscape cannot fit all prose, retain the title, core conclusion, critical figures, and image; shorten or hide only auxiliary explanation and English.
- User-specified layout or pagination directives override automatic choices when feasible. If they would cause clipping or illegibility, preserve the intent with the closest robust layout and note the adjustment.

## Vector-authored functional interaction

Use the interactive facade/function pattern only when the user supplies a base image, vector markup such as AI/SVG/PDF-compatible artwork, a color-to-function legend, and related detail images. Treat supplied geometry as authoritative: preserve visible paths, keep visual and hit layers separate, and resolve overlaps through layer order. Store approved path/mapping decisions in `report-plan.json` so later builds are deterministic. If inputs are incomplete, use a static function-analysis layout unless the missing mapping materially changes the report structure.

## Update Mode

Read [改稿与交付复核](references/revision-workflow.md) before editing. Use the final #deck and saved text overrides for affected content. When the user asks to sync only the outline, do not change the site, plan or exports.

**每次改网页都要同步正式《汇报大纲.md》，无需用户重复要求。** 唯一例外是用户明确要求不动大纲。改文案、图片、表格、版式、交互时同步对应小节及关联内容。增删、移动、合并、拆分时按页面 ID 核对全文的页码、区间、交叉引用、图注、目录及章节顺序。保留无关修改和原始快照。

1. Before editing, run `scripts/outline_sync.py inspect`, check source dependencies and save a restorable copy of affected files. Keep stable report, page and field IDs across renames. Compare the current deck, plan and build state.
2. An unverified or partial plan, changed local HTML, saved edits or missing plan sources require localized edits or a staged rebuild in a fresh directory. Never overwrite custom pages from a partial plan. Use `--update` only on a verified generated copy after comparing intended changes. Do not widen a local request to a whole-site rebuild.
3. After edits, use `propose` on the previously reviewed outline for ID-based renumbering. Reconcile prose, tables, image dependencies, layout notes and saved text in the draft. Recheck any technical disagreements against the supplied evidence without changing values by guesswork.
4. Review the draft against the final deck, then `record` to a separate candidate and `check` before and after publishing the outline. Follow the reference's checks for legacy inputs and unresolved references. Report remaining differences honestly. Re-test navigation and responsive behavior after structural changes.

Do not read or regenerate the entire HTML for a localized revision unless the defect is in shared runtime behavior. Do not add AI API calls or request API keys for this pipeline.

If a fixed renderer cannot preserve the approved layout or interaction for the supplied content, stop on that page and explain the concrete mismatch and available alternatives to the user. Do not silently substitute a plain analysis layout or remove content to make the build pass.
