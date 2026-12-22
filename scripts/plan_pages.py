#!/usr/bin/env python3
"""Turn project-scan.json into a deterministic page plan and a small AI exception queue."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from project_model import block_map, clean_title, write_json


LAYOUT_TYPES = {
    "区位地图": "map",
    "静态分析/交互地图": "map",
    "静态分析": "analysis",
    "分析图": "analysis",
    "单图分析": "analysis",
    "三项愿景": "vision3",
    "四项愿景": "vision4",
    "理念页": "concept",
    "设计思考": "design-thinking",
    "全幅效果图": "render",
    "左右图文": "render",
    "多图网格": "grid",
    "案例分析": "case-study",
    "规划条件": "planning",
    "上位规划": "planning",
    "总平面图": "masterplan",
    "技术指标": "native-table",
    "原生表格": "native-table",
    "立面功能交互": "function-zones",
    "方案对比": "comparison",
    "资金测算": "finance",
}

LAYOUT_CODES = {
    "cover": "S01",
    "contents": "S01",
    "map": "S08",
    "analysis": "S11",
    "grid": "S14",
    "vision3": "S13",
    "vision4": "S13-4",
    "concept": "S09",
    "design-thinking": "S23",
    "render": "S22",
    "case-study": "S24",
    "planning": "S25",
    "masterplan": "S21",
    "native-table": "S29",
    "function-zones": "S26",
    "comparison": "S27",
    "finance": "S28",
    "closing": "S01",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plan architectural report pages from project-scan.json")
    parser.add_argument("scan", help="project-scan.json created by scan_project.py")
    parser.add_argument("--plan", required=True, help="Output report-plan.json")
    parser.add_argument("--needs-ai", required=True, help="Output needs-ai.json")
    return parser.parse_args()


def stable_id(*parts: str) -> str:
    source = "|".join(parts)
    return "page-" + hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]


def blocks_named(blocks: dict[str, list[dict[str, Any]]], name: str) -> list[dict[str, Any]]:
    return blocks.get(name, [])


def first_text(blocks: dict[str, list[dict[str, Any]]], *names: str) -> str:
    for name in names:
        for block in blocks_named(blocks, name):
            if block.get("text"):
                return block["text"]
            if block.get("bullets"):
                return "\n".join(block["bullets"])
    return ""


def collect_images(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for block in blocks:
        for image in block.get("images", []):
            if image["target"] not in seen:
                seen.add(image["target"])
                result.append(dict(image))
    return result


def collect_links(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for block in blocks:
        result.extend(dict(item) for item in block.get("links", []))
    return result


def parse_safe_area(value: str) -> dict[str, str] | None:
    parts = [item.strip() for item in str(value).strip().strip("[]（）() ").split(",")]
    if len(parts) not in {3, 4}:
        return None
    if not all(re.fullmatch(r"\d+(?:\.\d+)?(?:%|px|vw|vh)", item) for item in parts):
        return None
    result = {"left": parts[0], "top": parts[1], "width": parts[2]}
    if len(parts) == 4:
        result["height"] = parts[3]
    return result


def settings_for(blocks: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    for block in blocks_named(blocks, "页面设置"):
        settings.update(block.get("directives", {}))
        for line in block.get("text", "").splitlines():
            if line.strip() in LAYOUT_TYPES:
                settings.setdefault("版式", line.strip())
    if settings.get('分页') == '一图一页':
        settings['分页'] = '每图一页'
    for source,target in [('安全区','safeArea'),('安全区-手机竖屏','safeAreaMobile'),('安全区-手机横屏','safeAreaLandscape')]:
        safe_area = parse_safe_area(str(settings.get(source,'')))
        if safe_area:
            settings[target] = safe_area
    if settings.get("文字位置"):
        settings["textAnchor"] = settings["文字位置"]
    return settings


def metrics_from(blocks: list[dict[str, Any]], *, parent: str | None = None) -> list[dict[str, str]]:
    metrics: list[dict[str, str]] = []
    for block in blocks:
        if block.get("title") not in {"技术指标", "数据"}:
            continue
        if parent and block.get("parent") not in {None, parent}:
            continue
        for bullet in block.get("bullets", []):
            match = re.match(r"^([^：:]+)[：:]\s*(.+)$", bullet)
            if match:
                metrics.append({"label": match.group(1).strip(), "value": match.group(2).strip()})
    return metrics


def infer_type(chapter_title: str, group_title: str, settings: dict[str, str], images: list[dict[str, Any]], links: list[dict[str, Any]]) -> str:
    explicit = settings.get("版式", "").strip()
    if explicit in LAYOUT_TYPES:
        return LAYOUT_TYPES[explicit]
    if "地图" in explicit:
        return "map"
    combined = f"{chapter_title} {group_title}"
    if any(word in group_title for word in ('上位规划','规划条件')):
        return 'planning'
    if '总平面' in group_title:
        return 'masterplan'
    if any(word in group_title for word in ('效果图', '鸟瞰图', '透视图', '人视图')):
        return 'render'
    if '指标' in group_title:
        return 'native-table'
    if "资金" in combined or any(Path(item["target"].split("#", 1)[0]).suffix.lower() in {".xlsx", ".xls", ".csv", ".tsv", ".pdf"} for item in links):
        return "finance"
    if "方案对比" in combined:
        return "comparison"
    if "案例" in combined:
        return "case-study"
    if "设计愿景" in combined:
        return "vision4" if len(images) >= 4 else "vision3"
    if any(word in combined for word in ('上位规划','规划条件')):
        return "planning"
    if "设计思考" in group_title:
        return "design-thinking"
    return "analysis"


def image_text(blocks, name, image, *, shared=False):
    """Bind named captions by exact alt text, never repeat the entire caption block."""
    text=first_text(blocks,name).strip()
    if not text or text in {'自动填充','自动','待补充'}:
        return ''
    lines=text.splitlines()
    for line in lines:
        match=re.match(r'^\s*(?:[-*]\s*)?([^：:]+)[：:]\s*(.+)$',line)
        if match and match[1].strip()==image.get('alt'):
            return match[2].strip()
    return text if shared and len(lines)==1 and not re.search(r'[：:]',text) else ''


def bind_render(page, blocks, queue):
    image=page['images'][0]
    page['conclusion']=image_text(blocks,'单图结论',image,shared=True) or page.get('conclusion','')
    notes=image_text(blocks,'图片说明',image)
    fields={m[1].strip().upper():m[2].strip() for m in re.finditer(r'(VIEW|FOCUS|视角|重点)\s*[:：]\s*([^｜|]+)',notes,re.I)}
    page['view']=fields.get('VIEW') or fields.get('视角') or image.get('alt','')
    page['focus']=fields.get('FOCUS') or fields.get('重点') or ''
    page['settings'].update({'background':'black','animation':'image-hero','viewer':True})
    if not page['conclusion'] or not page['focus']:
        add_exception(queue,page,'render-copy','仅依据该图和章节文字提炼本图结论、VIEW 与 FOCUS（可用辅助英文）；不得虚构项目事实。',[image.get('resolved') or image['target']],patch_fields=['conclusion','view','focus','titleEn'])


def masterplan_inputs(page, blocks, queue):
    """Keep the plan drawing and its full technical index on the same page."""
    images=page.get('images',[])
    table_images=[x for x in images if re.search('指标|表格|经济技术',x.get('alt',''))]
    page['images']=[x for x in images if x not in table_images][:1]
    page['attachments']=list(page.get('attachments',[]))+table_images
    if page['attachments'] and not page.get('table'):
        add_exception(queue,page,'masterplan-table','将附带指标表转换为原生 HTML 数据并用 attach_table.py 绑定本总平面页；逐值核对，不另建一页或只保留四项摘要。',[x.get('resolved') or x['target'] for x in page['attachments']],patch_fields=[])
    if not page.get('body') and not page.get('conclusion'):
        page['diagnostics']=['No masterplan notes supplied; omit prose rather than inventing a design claim.']


def plan_thinking_group(chapter, group, title, images, blocks, settings, queue):
    """One complete diagram per thought; placement decisions stay tied to that diagram."""
    pages=[]
    for index,image in enumerate(images or [None]):
        conclusion=image_text(blocks,'单图结论',image or {},shared=len(images)<=1) or first_text(blocks,'核心结论')
        page=make_page('design-thinking',chapter,group,title if len(images)<=1 else image.get('alt') or title,
                       sequence=index,images=[image] if image else [],conclusion=conclusion,
                       body=first_text(blocks,'正文'),titleEn=first_text(blocks,'英文辅助') if len(images)<=1 else '',settings=dict(settings))
        pages.append(page)
        if image and (not settings.get('safeArea') or not conclusion):
            add_exception(queue,page,'design-thinking-safe-area',
                          '参照P13–P15：完整居中底图、上方文字区内的双行页眉和一句结论。检查本图原有标注，确定三个画幅的文字留白区；非必要不改成侧栏、不加遮罩。',
                          [image.get('resolved') or image['target']],
                          patch_fields=['title','conclusion','titleEn','settings.safeArea','settings.safeAreaMobile','settings.safeAreaLandscape','settings.copyTop','settings.copyTopMobile','settings.copyTopLandscape'])
    return pages


def make_page(page_type: str, chapter: str, group: str, title: str, *, sequence: int = 0, **extra: Any) -> dict[str, Any]:
    page = {
        "id": stable_id(chapter, group, page_type, str(sequence), title),
        "type": page_type,
        "layout": LAYOUT_CODES[page_type],
        "chapter": chapter,
        "group": group,
        "title": title or group,
        "titleEn": "",
        "conclusion": "",
        "body": "",
        "images": [],
        "metrics": [],
        "settings": {},
    }
    page.update(extra)
    return page


def add_exception(
    queue: list[dict[str, Any]],
    page: dict[str, Any],
    code: str,
    question: str,
    inputs: list[str],
    *,
    owner: str = "model",
    patch_fields: list[str] | None = None,
) -> None:
    queue.append(
        {
            "pageId": page["id"],
            "pageType": page["type"],
            "code": code,
            "decisionOwner": owner,
            "question": question,
            "inputs": inputs,
            "patchFields": patch_fields or [],
        }
    )


def plan_scheme_group(chapter_title: str, group: dict[str, Any], queue: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    blocks = group.get("blocks", [])
    by_name = block_map(group)
    group_settings = settings_for(by_name)
    scheme_name = clean_title(group["title"].split("：", 1)[-1])
    concept_blocks = blocks_named(by_name, "设计理念")
    if concept_blocks:
        images = collect_images(concept_blocks)
        page = make_page(
            "concept",
            chapter_title,
            group["title"],
            scheme_name,
            sequence=len(pages),
            conclusion=concept_blocks[0].get("text", ""),
            images=images[:1],
            settings={**group_settings, "imageBackground": "black", "titleLines": [item.strip() for item in re.split(r"[，,：:]", scheme_name, maxsplit=1) if item.strip()]},
        )
        pages.append(page)
        if images and not page["settings"].get("safeArea"):
            add_exception(
                queue,
                page,
                "concept-safe-area",
                "确定建筑主体外的标题安全区、标题锚点和前景文字颜色。",
                [item["resolved"] or item["target"] for item in images[:1]],
                patch_fields=["settings.safeArea", "settings.textAnchor", "settings.textColor"],
            )

    render_blocks = blocks_named(by_name, "图片")
    render_images = collect_images(render_blocks)
    for index, image in enumerate(render_images):
        page = make_page(
                "render",
                chapter_title,
                group["title"],
                image.get("alt") or scheme_name,
                sequence=len(pages),
                conclusion='',
                body=first_text(by_name,'章节说明'),
                images=[image],
                settings={"background": "black", "animation": "image-hero", "viewer": True},
            )
        bind_render(page,by_name,queue)
        pages.append(page)

    for block in blocks_named(by_name, "总平面图和指标"):
        images = collect_images([block])
        page = make_page(
            "masterplan",
            chapter_title,
            group["title"],
            f"{scheme_name}总平面图",
            sequence=len(pages),
            images=images,
            body=block.get('text',''),
            attachments=collect_links([block]),
            metrics=metrics_from(blocks, parent="总平面图和指标"),
            settings={"viewer": True, "dragZoom": True},
        )
        masterplan_inputs(page,blocks,queue)
        pages.append(page)
        if not page["metrics"]:
            page["diagnostics"] = ["No native metrics found; do not infer values from an image."]

    for block in blocks_named(by_name, "功能分析"):
        images = collect_images([block])
        interaction = blocks_named(by_name, "功能交互")
        page_type = "function-zones" if interaction else "analysis"
        page = make_page(
            page_type,
            chapter_title,
            group["title"],
            f"{scheme_name}功能分析",
            sequence=len(pages),
            body=block.get("text", ""),
            images=images,
            settings={"viewer": True},
        )
        pages.append(page)
        if not interaction:
            add_exception(
                queue,
                page,
                "function-zone-mapping",
                "如需立面点击交互，请补齐底图、矢量标注、颜色与详情图的语义映射；否则保持静态分析页。",
                [item["resolved"] or item["target"] for item in images],
                patch_fields=["type", "layout", "zones", "settings.viewBox"],
            )
    return pages


def main() -> int:
    args = parse_args()
    scan_path = Path(args.scan).expanduser().resolve()
    if not scan_path.is_file():
        print(f"Scan file not found: {scan_path}", file=sys.stderr)
        return 2
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    project = scan.get("project", {})
    pages: list[dict[str, Any]] = []
    queue: list[dict[str, Any]] = []
    chapters_for_nav: list[dict[str, Any]] = []

    if project.get("cover", True):
        pages.append(make_page("cover", "", "", project.get("project_name_zh", "项目名称"), project=project))
    contents_placeholder = None
    if project.get("contents", True):
        contents_placeholder = len(pages)
        pages.append(make_page("contents", "", "", "目录"))

    preface=project.get('preface_chapters',0)
    if type(preface) is not int or preface<0:
        raise ValueError("preface_chapters must be a non-negative integer")
    scheme_render_pages: list[dict[str, Any]] = []
    for chapter in scan.get("chapters", []):
        chapter_title = chapter["title"]
        if clean_title(chapter_title) in {"结束页", "感谢聆听"}:
            continue
        chapter_en = chapter.get("titleEn", "")
        needs_chapter_en = not chapter_en
        chapter_start = len(pages)
        subchapters: list[dict[str, Any]] = []
        for group in chapter.get("groups", []):
            group_start = len(pages)
            queue_start = len(queue)
            by_name = block_map(group)
            if blocks_named(by_name, "设计理念") and (blocks_named(by_name, "总平面图和指标") or "方案" in group["title"]):
                group_pages = plan_scheme_group(chapter_title, group, queue)
                pages.extend(group_pages)
                scheme_render_pages.extend(item for item in group_pages if item["type"] == "render")
            else:
                blocks = group.get("blocks", [])
                settings = settings_for(by_name)
                images = collect_images(blocks)
                links = collect_links(blocks)
                from diagram_motion import options
                options(settings)
                page_type = infer_type(chapter_title, group["title"], settings, images, links)
                conclusion = first_text(by_name, "核心结论")
                body = first_text(by_name, "正文", "章节说明")
                title = first_text(by_name,'大标题') or clean_title(group["title"])

                from analysis_views import VIEWS
                if settings.get('版式') in VIEWS:
                    from diagram_motion import MODES, sources, prepare
                    page=make_page("analysis",chapter_title,group["title"],title,images=images,body=body,conclusion=conclusion,settings=settings)
                    pages.append(page)
                    if settings.get('版式') in MODES:
                        page['images']=sources(images,links,blocks,Path(scan['outline']).parent)
                        originals=[img.get('target','') for img in page['images']]
                        try:
                            notes=prepare(page,scan_path.parent/'diagram-cache')
                        except Exception as exc:
                            page['diagramIssue']=str(exc)
                            add_exception(queue,page,'diagram-source',str(exc) or type(exc).__name__,originals)
                        else:
                            if notes:
                                page['diagramReview']=notes
                                add_exception(queue,page,'diagram-review',' '.join(notes),originals)
                elif page_type == "case-study":
                    page = make_page(page_type, chapter_title, group["title"], title, conclusion=conclusion, body=body, images=images[:4], settings=settings)
                    pages.append(page)
                    if len(images) > 4:
                        add_exception(
                            queue,
                            page,
                            "case-image-selection",
                            "从候选案例图片中选择最能支持结论的三至四张。",
                            [item["resolved"] or item["target"] for item in images],
                            patch_fields=["images"],
                        )
                elif page_type == 'render':
                    for image_index,image in enumerate(images):
                        page=make_page('render',chapter_title,group['title'],image.get('alt') or title,sequence=image_index,conclusion=conclusion,body=body,images=[image],settings=dict(settings))
                        bind_render(page,by_name,queue)
                        pages.append(page)
                elif page_type == 'design-thinking':
                    pages.extend(plan_thinking_group(chapter_title,group['title'],title,images,by_name,settings,queue))
                elif page_type in {"vision3", "vision4", "planning", "map", "comparison", "finance", "native-table", "grid", "masterplan", "concept"}:
                    if page_type == "comparison" and len(images) < 2 and len(scheme_render_pages) >= 2:
                        images = [scheme_render_pages[0]["images"][0], scheme_render_pages[-1]["images"][0]]
                    page = make_page(page_type, chapter_title, group["title"], title, conclusion=conclusion, body=body, images=images, metrics=metrics_from(blocks), attachments=links, settings=settings)
                    points=first_text(by_name,'章节要点')
                    if points:page['points']=[x.strip() for x in points.splitlines() if x.strip()]
                    pages.append(page)
                    if page_type=='masterplan':
                        masterplan_inputs(page,blocks,queue)
                    if page_type=='concept' and images and not settings.get('safeArea'):
                        add_exception(queue,page,'concept-safe-area','确定不遮挡建筑的文字安全区。',[x.get('resolved') or x['target'] for x in images[:1]],patch_fields=['settings.safeArea'])
                    if page_type == "map":
                        map_config = project.get("map", {}) if isinstance(project.get("map"), dict) else {}
                        if map_config.get("enabled") and not map_config.get("site_polygon"):
                            add_exception(
                                queue,
                                page,
                                "map-site-geometry",
                                "提供与地图坐标一致的 GCJ-02 SITE 红线坐标；不要凭静态截图猜测。",
                                [item["resolved"] or item["target"] for item in images[:2]],
                                owner="user",
                                patch_fields=["settings.sitePolygon"],
                            )
                    if page_type in {"finance", "native-table"}:
                        table_images=images if page_type=='native-table' else [x for x in images if re.search('测算|估算|指标|表格',x.get('alt',''))]
                        page['attachments']=links+table_images
                        unresolved = [item["target"] for item in page['attachments']]
                        if unresolved:
                            page.setdefault("diagnostics", []).append("Run local table extraction and verify every displayed value before build: " + ", ".join(unresolved))
                            add_exception(queue,page,'native-table-extraction','转换并核对所提供的表格，使用 attach_table.py 绑定；不得以截图替代或省略数据。',unresolved,patch_fields=[])
                else:
                    paginate = settings.get("分页", "自动")
                    if images and (paginate == "每图一页" or len(images) > 1):
                        for image_index, image in enumerate(images):
                            pages.append(make_page("analysis", chapter_title, group["title"], image.get("alt") or title, sequence=image_index, conclusion=conclusion, body=body, images=[image], metrics=metrics_from(blocks), settings=settings))
                    else:
                        pages.append(make_page("analysis", chapter_title, group["title"], title, conclusion=conclusion, body=body, images=images, metrics=metrics_from(blocks), settings=settings))
            # Persist explicit keys independently of changing headings and page numbers.
            labels = settings_for(by_name).get('页面标识', '')
            if labels:
                keys = re.split(r'[,，\s]+',labels.strip())
                group_slice = pages[group_start:]
                if len(keys)!=len(group_slice) or not all(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*', k) for k in keys):
                    raise ValueError(f"页面标识需与实际页数逐个对应 {group['title']}")
                for page,key in zip(group_slice,keys):
                    for item in queue[queue_start:]:
                        if item['pageId']==page['id']:
                            item['pageId']=key
                    page['id']=key
            body_pages = [page for page in pages[group_start:] if page["type"] != "render"]
            if body_pages:
                section_en = group.get("titleEn", "")
                for page in body_pages:
                    page.update(chapterEn=chapter_en, sectionEn=section_en)
                if needs_chapter_en:
                    add_exception(
                        queue, body_pages[0], "body-heading-translation",
                        "将所列章名译为简短、准确的英文，保留页面中文标题。",
                        [f"章名：{clean_title(chapter_title)}"], patch_fields=["chapterEn"],
                    )
                    needs_chapter_en = False
            if len(pages) > group_start:
                subchapters.append({"title": clean_title(group["title"]), "target": group_start})

        if len(pages) > chapter_start:
            chapters_for_nav.append(
                {
                    "title": clean_title(chapter_title),
                    "titleEn": "",
                    "target": chapter_start,
                    "end": len(pages) - 1,
                    "subchapters": subchapters,
                }
            )

    if project.get("closing", True):
        pages.append(make_page("closing", "", "", "感谢聆听", project=project))

    if preface:
        if preface>=len(chapters_for_nav) or contents_placeholder is None:
            raise ValueError('目录前章节数应小于全部正文章节数，且须启用目录')
        contents=pages.pop(contents_placeholder)
        chapters_for_nav=chapters_for_nav[preface:]
        contents_placeholder=chapters_for_nav[0]['target']-1
        pages.insert(contents_placeholder,contents)
    if contents_placeholder is not None:
        pages[contents_placeholder]["chapters"] = chapters_for_nav
    from analysis_views import bind_views
    bind_views(pages)

    if len({p['id'] for p in pages})!=len(pages):
        print("重复页面标识，请在对应小节的页面设置指定不同的页面标识。",file=sys.stderr)
        return 2
    # A synchronized outline may include hand-authored views outside the planner.
    origin=Path(scan.get("outline",""))
    if origin.is_file():
        marker=re.search(r'<!-- report-sync-v1\n(.*?)\n-->',origin.read_text(encoding='utf-8-sig'),re.S)
        if marker:
            previous=[row[0] for row in json.loads(marker[1])['pages']]
            if previous!=[p['id'] for p in pages]:
                queue.append(dict(pageId=pages[0]['id'] if pages else '',pageType='report',
                    code='preserve-live-pages',decisionOwner='model',patchFields=[],
                    question='候选页序与已核对的网页不符。在副本逐页比对，定制页面优先局部修改。禁止用候选计划覆盖现稿。',
                    inputs=[f'已核对 {len(previous)} 页，候选 {len(pages)} 页']))
    plan = {
        "schemaVersion": 1,
        "sourceScan": str(scan_path),
        "project": project,
        "pages": pages,
        "chapters": chapters_for_nav,
        "defaults": {
            "renderAnimation": "image-hero",
            "languageHierarchy": "zh-primary",
            "mapFallback": "static",
            "mobileAuxiliaryText": "hide-when-needed",
        },
        "diagnostics": scan.get("diagnostics", {}),
        "summary": {
            "pages": len(pages),
            "deterministicPages": len({item["id"] for item in pages} - {item["pageId"] for item in queue}),
            "pagesNeedingJudgment": len({item["pageId"] for item in queue}),
            "exceptions": len(queue),
            "modelExceptions": sum(1 for item in queue if item.get("decisionOwner") == "model"),
            "userInputExceptions": sum(1 for item in queue if item.get("decisionOwner") == "user"),
        },
    }
    needs_ai = {
        "schemaVersion": 1,
        "sourcePlan": str(Path(args.plan).expanduser().resolve()),
        "empty": not queue,
        "count": len(queue),
        "instructions": "Resolve user-owned items from supplied coordinates/data. Review only model-owned items. Return a JSON merge patch keyed by pageId; do not rewrite HTML or technical values.",
        "items": queue,
    }
    write_json(Path(args.plan).expanduser().resolve(), plan)
    write_json(Path(args.needs_ai).expanduser().resolve(), needs_ai)
    print(json.dumps(plan["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
