# 汇报大纲格式

`汇报大纲.md` is the only authored text source. Keep global identity in YAML front matter and all slide text, conclusions, metrics, captions, and image references in the Markdown body. Resolve paths relative to this file.

## Front matter

Recognized fields:

| Field | Meaning | Requirement |
|---|---|---|
| `project_name_zh`, `project_name_en` | Project title | Chinese required; derive restrained English only when missing |
| `phase_zh`, `phase_en` | Design phase | Chinese required |
| `location_zh`, `location_en` | Project location | Optional |
| `date` | Cover date | `auto` uses current `YYYY.MM` |
| `company_zh`, `company_en` | Reporting organization | Optional |
| `logo` | Relative logo path | Optional |
| `cover`, `contents`, `closing` | Include boundary pages | Default `true` |
| `map.enabled` | Enable static/interactive map switch | Default `false` |
| `map.center` | Longitude and latitude | Required only for an interactive map |
| `map.zoom` | Initial zoom | Optional |
| `map.coordinate_system` | Coordinate system for supplied geometry | Use `GCJ-02` for AMap |
| `map.site_polygon` | Ordered SITE redline coordinates | Optional; at least three `[lng, lat]` pairs in GCJ-02 |
| `output.editable_html` | Keep editable source | Default `true` |
| `output.standalone_html` | Build one-file copy | Default follows user prompt |
| `output.a3_pdf` | Export A3 landscape PDF | Default follows user prompt |

Do not require service credentials in the outline. Accept them separately when the user explicitly supplies them for the generated project.

## Markdown hierarchy

- `# 01 章节名称`: one chapter and one contents card.
- `## 01.01 小节名称`: one content group, not necessarily one slide.
- Optional English follows a spaced slash in the same heading. For example, `# 02 产业与市场研判 / INDUSTRY & MARKET ANALYSIS` and `## 02.02 周边产业园供给与规模对比 / NEARBY INDUSTRIAL PARKS · SUPPLY & SCALE`. The contents use the Chinese titles.
- If a chapter translation is missing, prepare queues a short translation for `chapterEn`. The first header line is `中文章名 / ENGLISH CHAPTER NAME`. The second is the Chinese page title from `大标题` or the usual page title binding. Use `项目介绍 / PROJECT PROFILE` above 主创介绍 and `汇报结构 / REPORT STRUCTURE` above 目录. English subsection names are optional outline metadata.
- The optional blocks below belong to the nearest `##` group.
- Preserve source order. Do not infer a hidden chapter hierarchy from filenames.

Supported blocks:

- `### 页面设置`: optional directives as bullets.
- `### 大标题`: oversized statement text.
- `### 核心结论`: the owner-facing takeaway; usually prominent.
- `### 正文`: editable explanatory prose.
- `### 技术指标` or `### 数据`: values that must remain exact.
- `### 图片`: standard Markdown image references.
- `### 表格附件`: Excel/CSV/TSV, PDF, or raster table references that should become native HTML tables.
- `### 图片说明`: captions or visual emphasis notes keyed by image alt text.
- `### 单图结论`: per-image conclusion keyed by image alt text.
- `### 英文辅助`: user-supplied English; otherwise translate sparingly when useful.

## Page directives

Use Chinese key-value bullets under `### 页面设置`. All are optional.

```markdown
### 页面设置

- 页面目标：说明项目的城市区位价值
- 版式：自动
- 分页：自动
- 重要程度：核心
- 图片背景：黑色
- 图片操作：允许拖动缩放
- 文字位置：左下
- 安全区：[5vw, 14vh, 38vw, 52vh]
```

`文字位置` and `安全区` are optional deterministic overrides for image-overlay pages. `安全区` uses `[left, top, width, height]`; each value must include `%`, `px`, `vw`, or `vh`. Supplying a verified safe area lets the build run without a model deciding text placement. Do not use it to cover labels already embedded in a technical drawing.

For AMap, `map.site_polygon` is authoritative when present. Supply points in display order and in GCJ-02 so the redline aligns with the live map. If it is absent, keep the static fallback and place map georeferencing in the exception queue rather than guessing from a screenshot.

Recognized `版式` values: `自动`, `封面`, `目录`, `区位地图`, `静态分析/交互地图`, `三项愿景`, `四项愿景`, `理念页`, `设计思考`, `全幅效果图`, `左右图文`, `多图网格`, `案例分析`, `上位规划`, `规划条件`, `总平面图`, `技术指标`, `原生表格`, `分析图`, `单图分析`, `立面功能交互`, `方案对比`, `资金测算`, `结束页`.

`上位规划` and `规划条件` call the same `planning` / `S25` template (P19). Either `版式：上位规划` or `版式：规划条件` selects it. The same subjects in group headings are recognized automatically. Put the planning drawing in `图片`, exact control values in `技术指标` / `数据`, and requirements in `章节要点` or `正文`; preserve the supplied page title.

Recognized `分页` values: `自动`, `独立一页`, `与下一节合并`, `每图一页`. Automatic layout remains preferred when a named layout would clip or misrepresent the supplied content.

### Three distinct image-and-text patterns

- `设计思考`: P13–P15. Use `大标题` for the short blue headline within the upper text area and `核心结论` for the sentence below; put the diagram in `图片`. Leave `文字位置` and `安全区` unset for the default centered composition. For several diagrams in one group, each becomes a page: use concise image alt text as its headline and `单图结论` for its own sentence. Codex verifies blank space before binding offsets. Optional `安全区-手机竖屏` / `安全区-手机横屏` use the same rectangle format as `安全区`.
- `单图分析` (alias `分析图`): P22. `大标题` or the group name is the page heading; `核心结论` is the right sidebar's conclusion, and `正文` is optional supporting text. One complete analysis drawing stays on the left. This is not a full-bleed rendering or a text-over-image page.
- `三项愿景` / `四项愿景`: P18. Use `大标题` for the vision statement, `核心结论` for its supporting line, and three/four named images for the image-dominant cards. The paper-toned background and separate caption/image entrances are automatic.

## Images

Use ordinary Markdown image syntax:

```markdown
![城市区位](images/01-项目理解/城市区位.jpg)
![主入口效果图](images/03-方案设计/主入口效果图.jpg)
```

The alt text is the semantic image name and should match entries in `图片说明` or `单图结论`. Accept PNG, JPG/JPEG, WebP, SVG, and AVIF. Keep original technical drawings intact; crop only through non-destructive CSS positioning unless the user asks for a derived asset.

## Table attachments

Use ordinary Markdown links under `### 表格附件`. The link label is the semantic table name. An optional fragment identifies a workbook sheet.

```markdown
### 表格附件

- [经济技术指标](images/04-技术图纸/经济技术指标.xlsx#方案一)
- [资金测算](images/05-测算/方案估算.pdf)
- [房型统计表](images/04-技术图纸/房型统计表.png)
```

Accept XLSX/XLS, CSV/TSV, PDF, PNG, JPG/JPEG, and WebP. Convert a structured or legible source into a native HTML table automatically. Keep the attachment unchanged and preserve displayed values, units, notes, merged-cell meaning, and number precision. Prefer `### 表格附件` because it makes the intent explicit; if an image under `### 图片` is clearly table-dominant, classify and convert it automatically. If a critical value is unreadable or conflicting, ask the user rather than guessing.

## Interactive functional zoning

Use the optional `### 功能交互` block only when `版式：立面功能交互`. Keep the raster images in the ordinary `### 图片` block and refer to them here by their exact alt text. The vector markup path may point to AI, SVG, or PDF-compatible artwork.

```markdown
### 功能交互

- 交互底图：方案一功能总览
- 矢量标注：images/03-方案设计/功能分区标注.ai
- 区域：总部办公｜标注色：红色｜详情图：总部办公详图｜侧边：自动
- 区域：共享办公｜标注色：黄色｜详情图：共享办公详图｜侧边：自动
- 区域：城市客厅＋商业配套｜标注色：蓝色｜详情图：城市客厅详图｜侧边：自动
- 不交互：空中花园
```

The function name, color, and detail-image alt text form one explicit mapping. Do not infer that mapping from numeric filename order. `侧边` may be `左`, `右`, or `自动`; automatic placement should avoid the selected zone. Preserve the supplied vector geometry exactly.

## Rendering animation

### Per-image VIEW / FOCUS

Use the exact image alt text to bind each rendering's fields. This avoids repeating all image descriptions on every slide:

```markdown
### 单图结论

- 主入口效果图：开放门厅组织清晰的到达序列。

### 图片说明

- 主入口效果图：VIEW: MAIN ENTRANCE | FOCUS: ARRIVAL SEQUENCE
```

These entries are optional. Missing nontechnical wording can be completed by Codex from that image and the supplied design text in one bounded `render-copy` pass; no extra Markdown file is required. In a saved plan the fields are `conclusion`, `view`, `focus` and optional `titleEn`.

### Masterplan with full index

Under a `总平面图` group, put the drawing in `### 图片`, exact headline numbers in `### 技术指标`, supplied key points in `### 章节要点`, and the complete index in `### 表格附件`. A table-dominant image labeled `指标` beside a drawing in `### 总平面图和指标` is also recognized. Convert/verify the attachment and attach it to that masterplan page. The generated P27-style layout keeps the drawing, points, summary metrics and full table together; do not create a separate index page unless requested.

`全幅效果图` and `左右图文` rendering pages automatically use the staged `image-hero` entrance. The outline does not need an animation block. Add an animation directive only when the user explicitly wants to disable or replace the default behavior.

## Missing or ambiguous content

- Missing noncritical prose: omit it or use `待补充`, depending on whether the layout still reads cleanly.
- Missing critical facts or technical values: show `待确认`; never estimate.
- Missing image: keep a labeled placeholder only when the page is necessary; otherwise merge or omit the page.
- Conflicting page or image instructions: follow the most local explicit directive and report the conflict.

Use `assets/汇报大纲-template.md` as the blank authoring source and `assets/汇报大纲-example.md` as a complete example.

## Architectural analysis

These are opt-in additions for new pages. Preserve approved custom interactions on existing pages.

- Front matter `preface_chapters: 1` places the first content chapter before the contents and excludes it from chapter numbering in navigation. Zero is the default. Supply at least one regular chapter after it.
- Under `### 页面设置`, use `- 页面标识：site-plan` to retain an ID after a rename or reorder. For a multi-page group supply one distinct ID per page, comma-separated, in output order. Existing projects reuse their current IDs. Keep `site_polygon` as either an inline list or one numeric [longitude, latitude] pair per indented list item. Ignore archived HTML comments.
- `版式：意见索引` pairs nonempty lines under 正文 with the comma-separated page IDs in `意见目标`. Give each target a stable 页面标识. Check every jump and the chapter bar after reordering.
- `版式：滑动比选` takes two matching views in left/right order. Use the existing 方案对比 when the views differ or simultaneous full frames are wanted.
- See [分析图脚本与参数](diagram-motion.md) for analysis-only PDF/AI extraction, manual layers, verified alignment, timing and cache reuse. Use `版式：规划结构 / 功能分区 / 道路分级 / 交通流线 / 货物流线 / 人客流线 / 分期策略 / 材料分析` (choose one). Existing custom views remain under Update Mode.
- `版式：分层分析` takes one separable source PDF/AI or a base and one or more complete annotated states. Render source PDF/AI states on the same crop, scale and coordinate system, preserving the supplied paths. Match captions to semantic states. Confirm the final state against the supplied document. Export the final state for a static PDF. Do not infer layers from a flattened illustration.
- `版式：分户平面` takes two or more supplied complete layouts. Use each Markdown image's alt text as its unique button label, with the default first. For custom draggable subdivision, preserve the project's geometry, floor boundaries, area assumptions, add/merge/reset and touch behavior. A new draggable calculation requires a verified usable polygon and area basis. Label estimates separately from approved dimensions.
- Place captions and image links in `### 图片` for all drawing states. Keep one group per interaction and include 核心结论 and 正文 as needed. If the source is absent, confirm or retain the approved static illustration. Do not generate extra slides based on image count when an interaction was requested.

~~~markdown
## 上轮调整
### 页面设置
- 版式：意见索引
- 页面标识：review
- 意见目标：site-plan,unit-plan
### 正文
- 用地边界调整
- 标准层分户
~~~

For image dependencies and technical evidence see [改稿与交付复核](revision-workflow.md).
