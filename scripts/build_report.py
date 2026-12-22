#!/usr/bin/env python3
"""Compile report-plan.json into the bundled static architectural report site."""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from project_model import write_json
from report_components import AssetCopier, esc, compact_text, first_image, page_chrome
from report_templates import (section, heading, render_cover, render_contents, render_map, render_rendering, render_concept, render_design_thinking, render_case, render_vision, render_planning, render_masterplan, render_comparison, render_table, render_closing, render_analysis, render_grid)


DECK_END_MARKER = "\n</div>\n\n<!--\n  Advanced layout library."
EMPTY_IMAGE = "data:image/gif;base64,R0lGODlhAQABAAAAACw="


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a static report site from report-plan.json")
    parser.add_argument("plan", help="Path to report-plan.json")
    parser.add_argument("--output", required=True, help="Output report directory")
    parser.add_argument("--update", action="store_true", help="Update an existing output directory in place")
    return parser.parse_args()


def render_function_zones(page: dict[str, Any], number: int, total: int, copier: AssetCopier) -> str:
    zones = page.get("zones") or []
    if not zones:
        return render_analysis(page, number, total, copier)
    images = page.get("images") or []
    base = first_image(page)
    base_src = copier.copy(base)
    view_box = page.get("settings", {}).get("viewBox", "0 0 1000 600")
    if not re.fullmatch(r"-?\d+(?:\.\d+)?(?:\s+-?\d+(?:\.\d+)?){3}", str(view_box).strip()):
        view_box = "0 0 1000 600"
    zone_html = []
    vx,vy,vw,vh=[float(x) for x in view_box.split()]
    pattern_id='zone-image-'+re.sub('[^a-zA-Z0-9_-]','',page.get('id',str(number)))
    for index, zone in enumerate(zones):
        path_data = str(zone.get("path", "")).strip()
        if not path_data:
            continue
        detail_index = zone.get("detailImageIndex")
        detail = images[detail_index] if isinstance(detail_index, int) and 0 <= detail_index < len(images) else None
        color = str(zone.get("color", "#002FA7"))
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            color = "#002FA7"
        zone_html.append(f'<g class="advanced-function-zone" style="--zone-image:url(#{pattern_id})" data-function-zone="zone-{index+1}" data-title="{esc(zone.get("title",f"功能区域{index+1}"))}" data-meta="{esc(zone.get("titleEn",''))}" data-copy="{esc(zone.get("copy",''))}" data-detail-src="{esc(copier.copy(detail))}" data-detail-side="{esc(zone.get("side",'right'))}" tabindex="0" role="button"><path class="advanced-function-visual" d="{esc(path_data)}"></path><path class="advanced-function-hit" d="{esc(path_data)}"></path></g>')
    zone_html.insert(0,f'<defs><pattern id="{pattern_id}" patternUnits="userSpaceOnUse" x="{vx}" y="{vy}" width="{vw}" height="{vh}"><image href="{esc(base_src)}" x="{vx}" y="{vy}" width="{vw}" height="{vh}" preserveAspectRatio="xMidYMid meet"></image></pattern></defs>')
    body=heading(page,'FUNCTION ANALYSIS · INTERACTIVE')+f'''<div class="advanced-function-focus" data-function-focus data-anim="up"><figure class="advanced-function-stage"><img src="{esc(base_src)}" alt="{esc((base or {}).get('alt'))}" draggable="false"><svg class="advanced-function-overlay" viewBox="{esc(view_box)}" preserveAspectRatio="xMidYMid meet"><rect class="advanced-function-dim" x="0" y="0" width="100%" height="100%"></rect>{''.join(zone_html)}</svg><figure class="advanced-function-detail" data-function-detail-panel data-side="right" tabindex="0" role="button" aria-hidden="true"><img data-function-detail-image alt="" draggable="false"></figure><figcaption class="advanced-function-label" aria-live="polite"><div class="t-meta" data-function-focus-meta>FUNCTION ZONING</div><h3 data-function-focus-title>点击建筑区域查看功能</h3><p data-function-focus-copy>选中区域保持明亮，其余区域自动暗化。</p></figcaption></figure></div>'''
    return section(page,number,total,body,layout='S26',label='FUNCTION ANALYSIS · INTERACTIVE')


def render_page(page: dict[str, Any], number: int, total: int, copier: AssetCopier, project: dict[str, Any]) -> str:
    page_type = page.get("type")
    from analysis_views import VIEWS, render
    if page_type=='analysis' and page.get('settings',{}).get('版式') in VIEWS:
        return render(page,number,total,copier)
    if page_type == "cover":
        return render_cover(page, total, copier, project)
    if page_type == "contents":
        return render_contents(page, number, total)
    if page_type == "map":
        return render_map(page, number, total, copier, project)
    if page_type == "render":
        return render_rendering(page, number, total, copier)
    if page_type == "concept":
        return render_concept(page, number, total, copier)
    if page_type == "design-thinking":
        return render_design_thinking(page, number, total, copier)
    if page_type == "case-study":
        return render_case(page, number, total, copier)
    if page_type in {"vision3", "vision4"}:
        return render_vision(page, number, total, copier)
    if page_type == "planning":
        return render_planning(page, number, total, copier)
    if page_type == "masterplan":
        return render_masterplan(page, number, total, copier)
    if page_type == "comparison":
        return render_comparison(page, number, total, copier)
    if page_type == "grid":
        return render_grid(page, number, total, copier)
    if page_type == "function-zones":
        return render_function_zones(page, number, total, copier)
    if page_type in {"finance", "native-table"}:
        return render_table(page, number, total)
    if page_type == "closing":
        return render_closing(page, number, total, copier, project)
    return render_analysis(page, number, total, copier)


def navigation_html(chapters: list[dict[str, Any]], contents_index: int | None = 1) -> str:
    buttons = [f'<button class="chapter-index" type="button" data-chapter-target="{contents_index}"><span>INDEX</span></button>'] if contents_index is not None else []
    for index, item in enumerate(chapters, 1):
        buttons.append(f'<button type="button" data-chapter-target="{int(item["target"])}" data-chapter-range="{int(item["target"])}-{int(item["end"])}"><span class="chapter-nb">{index:02d}</span><span>{esc(item["title"])}</span></button>')
    return '<nav id="chapter-nav" class="is-boundary" aria-label="章节定位">' + "".join(buttons) + "</nav>"


def replace_runtime_shell(source: str, slides_html: str, plan: dict[str, Any]) -> str:
    start = source.find('<div id="deck">')
    if start < 0:
        raise ValueError("Reference site is missing #deck")
    content_start = start + len('<div id="deck">')
    end = source.find(DECK_END_MARKER, content_start)
    if end < 0:
        raise ValueError("Reference site deck end marker was not found")
    source = source[:content_start] + "\n" + slides_html + source[end:]
    project = plan.get("project", {})
    report_key = hashlib.sha1(str(project.get('project_name_zh','')).encode('utf-8')).hexdigest()[:12]
    source = re.sub(r'<html\b[^>]*>', f'<html lang="zh-CN" data-report-key="report-{report_key}" data-visual-version="architectural-v1">', source, count=1)
    source = re.sub(r'<title>.*?</title>', '<title>'+esc(project.get('project_name_zh',''))+' · '+esc(project.get('phase_zh',''))+'</title>', source, count=1)
    source = re.sub(r'(<div class="report-entry-title" data-entry-title>).*?(</div>)', lambda m:m[1]+esc(project.get('project_name_zh',''))+m[2], source, count=1)
    identity = f'{project.get("project_name_zh", "")} · {project.get("phase_zh", "")}'
    identity_en = f' / {project.get("project_name_en", "")} · {project.get("phase_en", "")}'
    ident_html = f'<div id="project-ident" class="is-boundary" aria-label="项目名称"><span class="zh">{esc(identity)}</span><span class="en">{esc(identity_en)}</span></div>'
    source, count = re.subn(r'<div id="project-ident".*?</div>', ident_html, source, count=1, flags=re.DOTALL)
    if count != 1:
        raise ValueError("Reference site project identity node was not found")
    contents_index=next((i for i,p in enumerate(plan.get('pages',[])) if p.get('type')=='contents'),None)
    source, count = re.subn(r'<nav id="chapter-nav".*?</nav>', navigation_html(plan.get("chapters", []),contents_index), source, count=1, flags=re.DOTALL)
    if count != 1:
        raise ValueError("Reference site chapter navigation node was not found")
    total = len(plan.get("pages", []))
    source = re.sub(r'<div id="page-count">.*?</div>', f'<div id="page-count">01 / {total:02d}</div>', source, count=1)
    return source


def main() -> int:
    args = parse_args()
    plan_path = Path(args.plan).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    if not plan_path.is_file():
        print(f"Plan not found: {plan_path}", file=sys.stderr)
        return 2
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    pending=[p for p in plan.get('pages',[]) if p.get('type') in {'masterplan','native-table','finance'} and p.get('attachments') and not (p.get('table') or p.get('tables'))]
    if pending:
        print('Convert and attach the supplied tables before building: '+', '.join(p['id'] for p in pending),file=sys.stderr)
        return 2
    skill_root = Path(__file__).resolve().parents[1]
    reference_site = skill_root / "assets" / "reference-site"
    if output.exists() and not args.update:
        print(f"Refusing to overwrite existing output without --update: {output}", file=sys.stderr)
        return 2
    if output.exists() and not (output / 'report-plan.json').is_file():
        print(f'Refusing to overwrite a hand-authored report: {output}', file=sys.stderr)
        return 2
    from diagram_motion import verify as verify_diagram
    for current_page in plan.get('pages',[]):
        if current_page.get('diagramReview'):
            print('分析图待复核 '+current_page['id']+' '+' '.join(current_page['diagramReview']),file=sys.stderr)
            return 2
        if current_page.get('diagramIssue'):
            print('分析图待核对 '+current_page['id']+' '+current_page['diagramIssue'],file=sys.stderr)
            return 2
        if current_page.get('diagram'):
            try:
                verify_diagram(current_page)
            except (OSError,ValueError) as exc:
                print('分析图待更新 '+current_page['id']+' '+str(exc),file=sys.stderr)
                return 2
    previous_key = None
    if output.exists() and args.update:
        missing=[item.get('target','') for p in plan['pages'] for item in p.get('images',[])
                 if not item.get('remote') and item.get('resolved') and not Path(item['resolved']).is_file()]
        if missing:
            print('源图不可用，已保护现稿。'+str(missing[:3]),file=sys.stderr)
            return 2
    if output.exists() and (output/'index.html').is_file():
        from outline_sync import inventory, drift
        current, _, saved, hashes = inventory(output)
        risks = drift(output, current, saved)
        old_state = json.loads((output/'build-state.json').read_text('utf-8-sig')) if (output/'build-state.json').is_file() else {}
        if old_state.get('mediaHashes') != hashes:
            risks.append('Media baseline missing or locally modified')
        if [p['id'] for p in current] != [p['id'] for p in plan['pages']]:
            risks.append('Page IDs or order changed')
        if risks:
            print('现稿含独立修改、结构变化或缺少可验证基线。保留现稿，改用局部更新或在新目录预演。'+json.dumps(risks,ensure_ascii=False),file=sys.stderr)
            return 2
        previous_key=old_state.get('reportKey')
    if not output.exists():
        output.mkdir(parents=True)
        shutil.copytree(reference_site / 'assets', output / 'assets', ignore=shutil.ignore_patterns('*.png','*.jpg','*.jpeg'))
        shutil.copytree(reference_site / 'tools', output / 'tools')
        shutil.copy2(reference_site / 'index.html', output / 'index.html')
    index_path = output / "index.html"
    if not index_path.is_file():
        print(f"Output is missing index.html: {index_path}", file=sys.stderr)
        return 2

    copier = AssetCopier(output)
    # Attach a resolved logo record once, without exposing credentials or modifying the outline.
    logo = plan.get("project", {}).get("logo")
    if logo:
        scan_path = Path(plan.get("sourceScan", ""))
        if scan_path.is_file():
            scan = json.loads(scan_path.read_text(encoding="utf-8"))
            logo_asset = next((item for item in scan.get("assets", []) if item.get("kind") == "logo"), None)
            for page in plan.get("pages", []):
                if page.get("type") in {"cover", "closing"}:
                    page["logoAsset"] = logo_asset
                    page["_planPath"] = str(plan_path)

    total = len(plan.get("pages", []))
    from analysis_views import bind_views, STYLE, SCRIPT, VIEWS
    bind_views(plan['pages'])
    slides = [render_page(page, index, total, copier, plan.get("project", {})) for index, page in enumerate(plan.get("pages", []), 1)]
    # Rebuild from the current visual shell, not an output's stale runtime.
    # Project-specific material belongs in the plan or source assets.
    source = (reference_site / 'index.html').read_text(encoding="utf-8")
    compiled = replace_runtime_shell(source, "\n\n".join(slides) + "\n", plan)
    # Keep standalone export independent of a CSS fetch, and updates synchronized.
    css=(reference_site / 'assets' / 'report-layouts.css').read_text(encoding='utf-8')
    compiled=compiled.replace('<link rel="stylesheet" href="assets/report-layouts.css">','<style id="report-layout-generalizations">'+css+'</style>')
    # A file:// working copy must retain the same entrance motion without a CDN.
    motion=base64.b64encode((reference_site / 'assets' / 'motion.min.js').read_bytes()).decode('ascii')
    compiled=compiled.replace("import('./assets/motion.min.js')",f"import('data:text/javascript;base64,{motion}')")
    compiled=re.sub(r'<link rel="(?:modulepreload|preload)"[^>]*>\s*','',compiled)
    if any(p.get('settings',{}).get('版式') in VIEWS for p in plan['pages']):
        compiled=compiled.replace('</head>',STYLE+'\n</head>',1)
        end=compiled.rindex('</body>')
        compiled=compiled[:end]+SCRIPT+'\n'+compiled[end:]
    if any(p.get('diagram') for p in plan['pages']):
        styles=(skill_root/'assets'/'diagram-motion.css').read_text('utf8')
        runtime=(skill_root/'assets'/'diagram-motion.js').read_text('utf8')
        compiled=compiled.replace('</head>','<style id="diagram-motion">'+styles+'</style>\n</head>',1)
        end=compiled.rindex('</body>')
        compiled=compiled[:end]+'<script id="diagram-runtime">'+runtime+'</script>\n'+compiled[end:]
    if previous_key:
        compiled = re.sub(r'(<html[^>]* data-report-key=")[^"]+',lambda m:m[1]+previous_key,compiled,count=1)
    from outline_sync import inventory, file_hash
    pages_new, _, _, media = inventory(output,compiled)
    if [p['id'] for p in pages_new] != [p['id'] for p in plan['pages']] or None in media.values():
        print("编译页标识或资源不完整，未写入新网页。", file=sys.stderr)
        return 2
    index_path.write_text(compiled, encoding="utf-8")
    if plan_path != output / 'report-plan.json':
        shutil.copy2(plan_path, output / "report-plan.json")
    write_json(
        output / "build-state.json",
        {
            "schemaVersion": 1,
            "visualVersion": "architectural-v1",
            "plan": str(plan_path),
            "pages": total,
            "assetsCopied": len(copier.cache),
            "indexHash": file_hash(index_path),
            "mediaHashes": media,
            "reportKey": re.search(r'<html[^>]* data-report-key="([^"]+)"', compiled)[1],
            "index": str(index_path),
        },
    )
    print(index_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
