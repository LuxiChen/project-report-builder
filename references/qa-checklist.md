# Delivery QA

Check only applicable sections. For localized changes, focus on affected pages and shared dependencies. For PDF or standalone export alone use the delivery checks in the relevant export guide.

Reuse the successful validation from `report_pipeline.py build` or `full` for unchanged output. After manual edits, a failed check or a skipped Node check, run `python scripts/validate_report.py <report-directory> --json` before browser review. Treat its output as the gate for missing files, invalid navigation, duplicate IDs, render-animation contracts, table shells, and inline-script syntax. Browser review should concentrate on used layout representatives, exception pages, and actual failures rather than rereading every unchanged page through the model.

## Source and content

- For a new build, preserve the supplied outline. For an update, follow [改稿与交付复核](revision-workflow.md). Synchronize the working outline unless the user explicitly excludes it. Check the final saved text, all page references, captions, chapter ranges, image paths and retained manual edits. Record and re-check the verified revision.
- Resolve missing SVG images, media, broken review jumps and duplicate page IDs. For shared edit keys, confirm intended mirroring or test saving both fields independently. Verify overlays, slide controls and table scroll areas do not intercept each other.
- Check pack inputs for registered source artwork and referenced original videos. Verify static and interactive deliverables separately.
- Every factual number and technical value matches the outline.
- Missing critical facts are marked `待确认`, not invented.
- No demo project names, captions, image paths, transit labels, or conclusions remain unless they also appear in the supplied outline.
- All used images were copied from user-provided sources; originals remain unchanged.
- Every cropped, transparent-background, or preview asset was regenerated when its source image was replaced; the page does not retain an older derived image under the same semantic role.
- Multi-state or interactive images follow the explicit semantic mapping in the outline rather than numeric filename order.
- HTML contains only relative local asset paths, except deliberate external map/library URLs.

## Structure and navigation

- Cover, contents, chapters, subchapters, and closing follow the final outline order.
- The number of `.slide` sections matches the visible page total.
- Contents cards and subchapter links reach the intended first page.
- Chapter ranges and active states match the final slide indices.
- Browser Back returns after a contents or chapter jump.
- Cover and closing omit ordinary project headers/page numbers; inner slides have nonoverlapping bilingual project identity.

## Visual behavior

- 分析图按 [分层与动效](diagram-motion.md) 核对底图、标注范围、流线方向、文字和图例顺序。比较入页首帧、完成帧与源图，确认无闪现、错位、重复描画或遮挡。
- 检查回翻、快速跳转、触屏开关、分户切换、分期标注、材料分组及静态打印。手工校准过的方案需逐张比对轴网。
- 替图后重新 prepare，确认变更源图重新提取，其余图件命中缓存。检查动效资产仅按需注入，既有效果图与非目标页面保持原样。

- Presentation mode has a concise brand-aligned entrance sequence; it exits within about 1.1 seconds, does not delay editing, and is skipped by reduced-motion or low-power mode.
- Every rendering/effect-image slide uses the staged `image-hero` entrance automatically: image first, then Chinese title/conclusion, then optional metadata. Re-entering the slide replays it; editing, reduced-motion, and low-power modes reveal it statically.
- No title, conclusion, footer, page number, or project header overlaps another element.
- Wide renders are centered on black and meet a viewport edge; square renders use left/right composition.
- Text never covers the building body on rendering pages.
- Rendering has both VIEW and FOCUS with this image's own content, and the visible typography/spacing follows the shell, not merely an `S22` attribute.
- Masterplan drawing, supplied points, summary numbers and full supplied index appear on the same page. A supplied table that has not been converted must not silently disappear.
- When changing the compiler, run `python scripts/test_report_templates.py`; validate generated output rather than only the reference site's hand-written examples.
- Masterplans and analysis drawings remain legible and open in the single-image viewer.
- Confirm the bilingual label and Chinese page title use two compact lines with the same left edge on body pages, the design team introduction and contents.
- For design-thinking, keep the complete image centered. Check the upper text area against each source image so the body heading and conclusion avoid embedded labels.
- When single-image analysis is used, confirm the P22 composition: contained drawing on the left, technical page heading above, conclusion on the right (below on portrait). Vision keeps P18's paper background and separate caption/image entrance targets.
- Important conclusions have projector-safe contrast; auxiliary English remains subordinate.
- Idle navigation and HUD fade correctly; DRAG controls remain visually quiet.

## Interactive functional zoning

Apply these checks only when the report contains `S26` interactive functional zoning:

- Overlay the web zones against the supplied AI/SVG/PDF-compatible markup at the same view box and confirm the visible paths match; do not accept geometry changed for click convenience.
- Click every supplied interactive zone once and confirm its Chinese name, source color, detail image, and panel side match the outline mapping.
- Where supplied zones overlap, confirm the intended visible top zone receives the click through layer order while both original paths remain unchanged.
- Confirm the selected zone stays legible, other areas dim, the detail panel does not cover the selected building area, and the detail image opens in the existing viewer.
- Repeat the zone-to-detail check at desktop, phone portrait, and phone landscape sizes.

## Native tables

Apply these checks only when the report contains a table converted from Excel/CSV, PDF, or a raster table image:

- Compare every visible heading, value, unit, subtotal/total, calculation basis, and note against the source. Do not accept reformatted values that change precision or meaning.
- Confirm the converted content uses semantic HTML table elements rather than the source screenshot, and that source merged cells retain their grouping with `rowspan`/`colspan` where applicable.
- Confirm the table uses `table-layout:auto` and all `<col>` elements remain `width:auto`; no individual column has a fixed width or percentage.
- Confirm short data cells stay intact while long descriptions and notes wrap naturally. A table with remaining content consumes wheel/touch input for reading; a fitting table or a table at the requested-direction boundary releases wheel input so slide navigation still works.
- Confirm column headings remain discoverable while scrolling, the table region is keyboard-focusable and labeled, and table cells participate in the light editor.
- For workbooks, compare displayed cell values and number formats on each report-relevant sheet; do not recalculate formulas or import hidden/auxiliary sheets unless requested.

## Responsive checks

Test at least:

- desktop `1920×1080` or equivalent 16:9;
- phone portrait around `390×844`;
- phone landscape around `844×390`.

At each size confirm slide navigation, contents links, overlay viewer, full-screen/escape behavior, and absence of clipped critical text. On landscape phone, hiding auxiliary text is acceptable; hiding the core conclusion or critical figure is not.

## Runtime and delivery

- Inline JavaScript syntax is checked by the validator. Fix any reported failure before delivery.
- Open through a local static server and check the browser console.
- Verify edit mode only appears in an authorized `?mode=edit` session and presentation preview can return to the editing workbench.
- Confirm missing/invalid map credentials retain the static map and do not break slide navigation.
- If requested, rebuild the standalone HTML and open it directly.
- For [PDF export](editable-pdf.md) or [standalone / ZIP delivery](packaging.md), follow the corresponding verification steps.

## Skill hygiene

The installed skill itself must not contain real map credentials, generated PDFs, standalone output, browser profiles, caches, or customer runtime data.
