# Swiss architectural report layout system

The canonical implementation is the bundled approved runtime in `assets/reference-site/index.html` plus `assets/reference-site/assets/report-layouts.css`. `scripts/report_templates.py` binds project data to its structures. The bundle is self-contained; future builds must not depend on an absolute path to the original project. Do not redraw a simplified deck in Python.

## Approved parity contract

- **Two-line headers** pair the bilingual chapter label with the Chinese page title. Left-align both lines and tighten their vertical spacing. Use the same header on the design team introduction and contents. On vision, concept and design-thinking layouts, align both lines in the existing text area. Rendering pages retain the original rendering layout.
- **Rendering (`S22`)** keeps its own chrome, image, and caption block. `.render-stage.top.report-render` for wide views; `.render-stage.side.report-render` for squarer/portrait views. `.render-photo` and `.render-info` remain siblings, image centered on black with `object-fit:contain`, no building crop. Text comprises Chinese title, this image's conclusion, and `.render-meta` with exactly `VIEW` and `FOCUS`. Use source captions or a bounded `render-copy` decision to supply them, not invented scene descriptions. `settings.renderVariant` or an explicit layout can override the ratio rule.
- **Masterplan (`S21`, P27)**: `.plan-grid.report-plan-grid` contains a `.plan-figure[data-static-map]` and `.plan-side`. The side contains supplied headline metrics, supplied `points`/conclusion and `.technical-index-panel` with the full native table. The table is not replaced by the four KPIs. A table attachment remains attached to this page; run extraction and `attach_table.py` before compiling. Missing metrics or prose are omitted rather than fabricated. Full data stays scrollable on mobile.
- **Design thinking (`S23`, P13–P15)**: `.full-analysis-hero.analysis-thought-page` contains a centered `.analysis-image-plane` with the source image at its native aspect ratio, and a separate `.analysis-thought-copy[data-anim="title"]`. Use the default upper centered text area with a left-aligned body heading. Set the Chinese title at `clamp(48px,4.25vw,82px)` / weight 800 / blue, plus one cyan-blue conclusion. Keep original diagram labels intact; no mask or destructive crop. Do not mix in the old `.advanced-analysis-copy` layout or force `left:5vw;width:38vw;translate:none`. Verify blank space per source image, then store only needed offsets in the plan. Multiple source diagrams create one thought per image, with its own title/conclusion.
- **Single-image analysis (`S11`, P22)**: `render_analysis` is the fixed Python renderer for both `单图分析` and `分析图`. Use `.arch-head.technical-head` above `.report-analysis-layout`, with `.source-analysis.report-analysis-image` on the left and `.analysis-note` on the right. The drawing uses `object-fit:contain`, not a hero crop; the sidebar conclusion sits at the lower edge. Prose is optional. The existing viewer opens the full drawing on desktop and phones.
- **Vision (`S13` / `S13-4`, P18)**: `render_vision` binds three or four images to `.vision-reframe` on a paper-toned background, with a large statement above the image-dominant grid. Each caption and its image are separate motion targets; do not animate them as one figure. Preserve the phone portrait 2-column arrangement and compact landscape captions.
- **Typography**: preserve the bundled font families, weights and breakpoints. The approved desktop technical heading is `clamp(28px,3.15vw,58px)`; rendering title `clamp(28px,2.8vw,52px)`; analysis conclusion `clamp(21px,1.8vw,35px)` and prose `clamp(13px,.95vw,18px)`; compact plan figures `clamp(23px,2vw,38px)`. Use the existing phone overrides, not a second generic font scale. Chinese is primary.
- **Page changes**: retain the 280 ms outgoing-page dissolve with a stationary incoming page, not a wide horizontal slide or flash cut. Keep the decoded-image warmup, rapid-wheel guard, dynamic bottom page strip, named overview, and idle hiding shared with chapter navigation.
- **Per-page entrances**: render image rises/fades from scale .975 first, then copy, then VIEW/FOCUS. Ordinary body copy rises 14 px (8 px on compact screens) and fades over 400 ms; opaque card backgrounds and dividers remain fixed. Vision text/captions and images are separate targets. Replay on entry, with static visibility in editing/reduced-motion/low-power modes. Do not animate a white text-block backing.
- **Other fixed types**: analysis uses `.report-analysis-layout` + `.analysis-note`; cases use `.case-layout`; 3/4-card vision uses the paper-toned `.vision-reframe`; planning uses `.metric-layout.planning-reframe`; eight-character concepts use two bold four-character lines; comparison uses `.compare-grid.equalized`; finance uses `.finance-layout` and native `.estimate-table`; cover/closing share the approved blue identity. Multi-image grids must render every selected image.

When modifying a renderer or shared shell, run `python scripts/test_report_templates.py` and review a representative generated page at desktop, phone portrait and phone landscape. Do not consider an animation attribute or layout code alone proof of parity: the expected child structure must be present.

The Python planner and compiler own ordinary instances of these patterns. Fix page *types*, not page numbers: chapter changes may move a masterplan from one index to another while it remains `S21`. Use a bounded plan patch only for verified safe areas, image selection, map geometry, or vector-zone mappings that cannot be derived from the outline.

- Keep four masterplan KPIs in a **2-column × 2-row grid** on desktop, phone portrait and phone landscape, including project overrides. Adjust gaps, type size or table scrolling to fit. Get user approval before changing this arrangement.
- If mobile landscape has limited space, preserve the title, conclusion, key figures and drawing. Shorten or hide only secondary explanations and English.
- For S26, keep approved paths and function mappings in report-plan.json for future builds. Missing inputs call for static analysis unless they affect structure or contradict an agreed interaction.

## Layout catalog

| Pattern | Reference | Use |
|---|---|---|
| Cover / contents | `S01` | Cover identity and generated chapter index |
| Location / map | `S08` | Left conclusion and right map or static/interactive switch |
| Three-part vision | `S13` | Three balanced goals or strategies |
| Concept statement | `S09` | One large concept, supporting text, and background image |
| Rendering stage | `S22` | Full-width or left/right render pages on black |
| Masterplan | `S21` | Drawing + supplied key points + headline metrics + full native index on one page |
| Single-image analysis | `S11` | P22-style complete drawing + right-hand conclusion; aliases 单图分析 / 分析图 |
| Analysis grid | `S14` | Multiple related diagrams with their captions and a shared conclusion |
| Design-thinking overlay | `S23` | One supplied analysis image with concise HTML title/conclusion positioned in its safe blank area |
| Case study | `S24` | Three or four images, exact case facts, and one transferable design lesson |
| Four-card vision | `S13-4` | One dominant vision statement followed by four balanced image cards |
| Upper-level planning / planning conditions | `S25` | Aliases 上位规划 / 规划条件; P19 planning drawing, critical metrics, and control requirements |
| Interactive functional zoning | `S26` | Clickable vector-authored facade/function zones with linked detail images |
| Equalized scheme comparison | `S27` | Two alternatives at the same visible size and ratio with complete names and concise differences |
| Financial estimate | `S28` | Native financial table with automatic columns and a small set of exact headline values |
| Native data table | `S29` | Editable technical/economic table converted from Excel, CSV, PDF, or a table image |
| Closing | `S01` / `data-page-type="closing"` | Blue identity, one-line thanks and project title |

Search by `data-layout` and `aria-label` to locate the exact HTML blocks. Preserve shared CSS and JavaScript unless the requested content requires a general improvement.

## Selection rules

1. Use an explicit outline layout when it fits.
2. Otherwise choose by content purpose before image shape.
3. Use image shape to choose a variant within the pattern:
   - aspect ratio `>= 1.45`: wide, centered image stage with compact text band;
   - `0.82–1.45`: left image plus right text on black;
   - `< 0.82`: avoid a tiny isolated portrait; pair it with text or related images.
4. For two to four related analysis diagrams, use one dominant diagram plus supporting images or a controlled grid. Avoid equal tiny thumbnails when one image carries the decision.
5. For a masterplan, emphasize only total site area, total floor area, FAR, and building height unless the outline requests different headline metrics. Keep bilingual labels subordinate to the values.
6. Technical analysis slides need an explicit conclusion. Shrink the technical title before shrinking the conclusion or critical drawing.

## Advanced patterns

- `S23` keeps the supplied analysis image intact and places new HTML text only in a verified blank area. Its default is the upper P13–P15 text area, centered as a block. In `settings`, use `copyTop`, `copyTopMobile`, and `copyTopLandscape` when only the vertical offset needs adjustment. For a custom rectangle, use `safeArea`, `safeAreaMobile`, and `safeAreaLandscape`; a desktop-only rectangle must not force a narrow desktop column onto the phone layout. Do not cover labels already embedded in the drawing.
- `S24` supports three- and four-image variants. Keep sourced case facts exact and make the design lesson more prominent than auxiliary English.
- `S13-4` uses one primary vision statement above four equal cards. On constrained landscape screens, retain the main statement and card names while hiding card prose first.
- `S25` is the same fixed `render_planning` template for `上位规划` and `规划条件`, whether selected by a layout directive or recognized subject heading. It retains the P19 drawing + metric grid + requirement-list composition. Emphasize only supplied values and requirements; do not infer missing controls. A planning heading takes priority over a generic table/PDF-attachment inference.
- `S27` gives both alternatives the same image box, crop policy, caption hierarchy, and name space. Show the complete Chinese scheme names; use English only as a secondary line.
- `S28` converts a supplied spreadsheet or legible estimate table image/PDF into one or more semantic native tables and pairs them with only the exact values selected in the outline. Preserve section headings, totals, units, calculation bases, and notes; never infer a financial value.
- `S29` is the reusable dense-table pattern. Use `table-layout:auto` and `col{width:auto}` so every column participates in intrinsic width allocation. Do not assign fixed widths or percentages to individual columns. Keep short data cells unbroken, let descriptive cells wrap, and place the table in an accessible `data-table-scroll` region on narrow screens. Follow `native-tables.md` for extraction and verification.

## Rendering motion contract

All `S22` rendering/effect-image slides use `data-animate="image-hero"` automatically. The image begins first, followed by the Chinese title/conclusion and the VIEW/FOCUS fields. Replay the sequence whenever the slide becomes active. Keep the approved `rImageHero` recipe; bypass staged motion in editing, reduced-motion, and low-power modes. An outline does not need to request this behavior. The compiler embeds the motion module so the file:// working copy does not depend on a CDN for motion.

## Interactive functional zoning contract

Use `S26` only with an explicit base image, vector markup, color legend, and function-to-detail-image mapping.

- Preserve the vector source's view box and visible zone paths exactly.
- Keep a visual path and a larger transparent hit path as separate layers. A hit path may improve pointer access but must represent the same visible zone.
- Resolve overlapping zones with SVG order or hit-layer order, not by trimming one zone.
- Store function title, auxiliary English, detail-image path, and preferred detail-panel side as data attributes so the behavior is content-driven.
- Dim the unselected base image, keep the selected area legible, and place the detail panel on the side that avoids the selected building area.
- The detail image opens in the existing single-image viewer. On phone portrait it may move below the selected area; on phone landscape it should remain beside it when space allows.

## Derived asset freshness

Transparent-background, cropped, and preview images are derived assets, not new sources. In update mode, if the source image is replaced, regenerate its derived copies and update their references before visual QA. Prefer an output name containing a short source-content hash when browser caching or repeated replacement is likely.

## Content density

- One main conclusion per slide.
- Split when a slide has more than one independent decision, more than four critical figures, or images that must each be read at useful size.
- Merge when two adjacent groups are short, causally related, and can share one visual hierarchy.
- `每图一页` creates a rendering sequence and uses `单图结论` where available.

## Navigation contract

Targets in the current deck are zero-based slide indices. After building the final slides:

- regenerate every `.toc-row`, `.toc-sub-link`, and `#chapter-nav` button;
- set `data-toc-target` and `data-chapter-target` to the final zero-based index;
- set `data-chapter-range` to the inclusive zero-based start/end range;
- ensure chapter cards jump to the first slide of the chapter and subchapter links jump to their first slide;
- keep `historyMode:'push'` so browser Back returns to the previous slide;
- derive the visual page total from the actual `.slide` count.

## Responsive contract

- Desktop layout must remain visually unchanged at ordinary wide viewports.
- Phone portrait and landscape retain title, core conclusion, critical values, and the main image.
- Auxiliary English and low-priority prose may be shortened or hidden on constrained phone landscape.
- Render, metric, masterplan, and analysis images remain available to the single-image viewer on desktop and mobile.
- Drag controls remain subtle and only intercept wheel/gesture navigation while active.

## Color and hierarchy

- Retain IKB blue `#002FA7` as the identifying accent.
- Rendering pages use black overflow/background.
- Chinese is primary. English is smaller, less prominent, and never competes with the main conclusion.
- Improve projection contrast for important conclusions; do not solve weak contrast by making all secondary text white.
