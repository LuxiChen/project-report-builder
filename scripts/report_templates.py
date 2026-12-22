"""Content-driven layouts; visual tokens and motion live in the bundled shell.

No project names, technical values, image assignments or map credentials belong here.
"""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any
import json
import re
from project_model import image_size
from report_components import AssetCopier, esc, compact_text, split_points, first_image, page_chrome, has_body_headings, _css_length


def section(page, number, total, body, *, classes='light', layout=None, motion='grid-reveal', label='PROJECT REPORT', bare=False):
    if has_body_headings(page):
        classes += " compact-body-heading"
    chrome = '' if bare else page_chrome(number, total, label, dark='dark' in classes, page=page)
    return f'<section class="slide {classes}" data-layout="{esc(layout or page.get("layout"))}" data-animate="{motion}" data-page-type="{esc(page.get("type"))}" data-page-id="{esc(page.get("id"))}" aria-label="{esc(page.get("title"))}"><div class="canvas-card"{chr(32)+"style=\"padding:0\"" if bare else ""}>{chrome}{body}</div></section>'


def section_heading(page, fallback):
    if has_body_headings(page):
        return ""
    return f'<div class="t-meta">{esc(page.get("titleEn") or fallback)}</div>'

def heading(page, label='', technical=True):
    return f'<div class="arch-head{" technical-head" if technical else ""}" data-anim="head">{section_heading(page, label)}<h2 class="arch-title">{esc(page.get("title"))}</h2></div>'


def img(item, copier, extra=''):
    return f'<img src="{esc(copier.copy(item))}" alt="{esc((item or {}).get("alt"))}" loading="lazy" decoding="async" {extra}>'


def paragraphs(value, cls=''):
    if isinstance(value,list): value='\n'.join(str(x) for x in value)
    return ''.join(f'<p{(" class="+chr(34)+cls+chr(34)) if cls else ""}>{esc(p)}</p>' for p in split_points(value, 12))


def render_cover(page, total, copier, project):
    title = project.get('project_name_zh') or page.get('title')
    lines = page.get('settings', {}).get('titleLines') or [title]
    if len(lines)==1 and len(title)>18:
        lines = [title[:len(title)//2], title[len(title)//2:]]
    date = project.get('date')
    date_text = datetime.now().strftime('%Y.%m') if not date or str(date).lower()=='auto' else str(date)
    logo = img(page['logoAsset'],copier,'class="original-cover-logo"') if page.get('logoAsset') else ''
    body=f'''<div class="original-cover report-cover"><canvas class="ascii-bg" aria-hidden="true"></canvas>
    <div class="original-cover-chrome"><div class="cover-meta"><span>{esc(project.get('phase_en'))}</span><span>{esc(project.get('location_en'))}</span></div></div>
    <div class="original-cover-center" data-anim="title"><h1 class="original-cover-project">{''.join('<span>'+esc(x)+'</span>' for x in lines)}</h1><div class="original-cover-en">{esc(project.get('project_name_en'))}</div><div class="original-cover-scheme">{esc(project.get('phase_en'))} · {esc(project.get('phase_zh'))}</div></div>
    <div class="original-cover-bottom"><div class="original-cover-date" {'data-current-month' if str(date or 'auto').lower()=='auto' else ''}>{esc(date_text)}</div>{logo}</div>
    <div id="preflight-panel" aria-live="polite"><div id="preflight-status"><span data-preflight-text>正在准备核心图片</span><span data-preflight-progress>0%</span></div><button id="presentation-start" type="button" disabled>START · 开始汇报</button></div></div>'''
    return section(page,1,total,body,classes='accent',layout='S01',bare=True)


def render_contents(page, number, total):
    chapters=page.get('chapters',[])
    rows=[]
    for i,c in enumerate(chapters,1):
        subs=' / '.join(f'<button class="toc-sub-link" type="button" data-toc-target="{int(s["target"])}">{esc(s["title"])}</button>' for s in c.get('subchapters',[]))
        rows.append(f'<article class="toc-row is-link" data-toc-target="{int(c["target"])}" tabindex="0" role="link"><div class="toc-num">{i:02d}</div><div><h3>{esc(c["title"])}</h3><div class="toc-subnav">{subs}</div></div></article>')
    columns = 3 if len(chapters)>4 else 2
    body=heading(page,'REPORT STRUCTURE',False)+f'<div class="toc-grid six report-toc" style="--toc-columns:{columns};--toc-rows:{max(1,(len(chapters)+columns-1)//columns)}" data-anim="up">{"".join(rows)}</div>'
    return section(page,number,total,body,layout='S01',label='TABLE OF CONTENTS')


def render_analysis(page, number, total, copier):
    body=heading(page,'ANALYSIS · CONCLUSION')+f'''<div class="report-analysis-layout" data-anim="up"><figure class="source-analysis report-analysis-image">{img(first_image(page),copier,'draggable="false"')}</figure><aside class="analysis-note"><div class="note-index">KEY FINDING</div><h3>{esc(page.get('conclusion') or page.get('title'))}</h3>{paragraphs(page.get('body',''),'detail')}</aside></div>'''
    return section(page,number,total,body,label='PROJECT ANALYSIS')


def render_grid(page, number, total, copier):
    images=page.get('images') or []
    figures=''.join(f'<figure>{img(item,copier)}<figcaption>{esc(item.get("alt"))}</figcaption></figure>' for item in images)
    body=heading(page,'ANALYSIS · DIAGRAMS')+f'<div class="report-media-grid" style="--media-columns:{2 if len(images)>1 else 1}">{figures}</div><div class="report-grid-note" data-anim="body"><h3>{esc(page.get("conclusion"))}</h3>{paragraphs(page.get("body",""))}</div>'
    return section(page,number,total,body,label='PROJECT ANALYSIS')


def render_map(page, number, total, copier, project):
    config=project.get('map') or {}
    static=f'<div class="map-stage access-map-panel is-active" data-map-panel="static">{img(first_image(page),copier,"draggable=\"false\"")}</div>'
    live=tabs=''
    if config.get('enabled'):
        center=','.join(str(x) for x in config.get('center',[])[:2])
        polygon=page.get('settings',{}).get('sitePolygon') or config.get('site_polygon',[])
        tabs='<div class="map-mode-tabs" role="tablist" aria-label="地图显示方式"><button class="map-mode-tab" type="button" role="tab" aria-selected="true" data-map-mode="static">静态分析</button><button class="map-mode-tab" type="button" role="tab" aria-selected="false" data-map-mode="live">交互地图</button></div>'
        live=f'<div class="map-stage access-map-panel" data-map-panel="live" data-live-project-map><div class="project-live-map" id="project-live-map-{number}" data-center="{esc(center)}" data-zoom="{esc(config.get("zoom",16))}" data-site-polygon="{esc(json.dumps(polygon))}" data-amap-key="" data-amap-security-code=""><div class="project-map-fallback">{img(first_image(page),copier)}</div></div><div class="map-controls map-live-controls"><button class="map-control" type="button" data-live-map-action="in" aria-label="放大地图">+</button><button class="map-control" type="button" data-live-map-action="out" aria-label="缩小地图">−</button></div><div class="map-network-status" data-live-map-status>交互地图待加载</div><div class="map-attribution">© 高德地图</div></div>'
    body=heading(page,'SITE INTERPRETATION',False)+f'<div class="map-layout report-map-layout" data-anim="up"><aside class="map-copy compact-map-copy"><div class="map-intro"><h3>{esc(page.get("conclusion") or page.get("title"))}</h3>{paragraphs(page.get("body",""))}</div></aside><div class="map-stage access-map-switcher" data-map-switch>{tabs}{static}{live}</div></div>'
    return section(page,number,total,body,label='LOCATION · CONTEXT')


def render_rendering(page, number, total, copier):
    image=first_image(page)
    settings=page.get('settings') or {}
    ratio=(image or {}).get('aspectRatio')
    if not ratio and (image or {}).get('resolved') and Path(image['resolved']).is_file():
        w,h=image_size(Path(image['resolved']))
        ratio=w/h if w and h else None
    variant=settings.get('renderVariant') or ('side' if ratio and ratio<1.45 else 'top')
    if settings.get('版式')=='左右图文': variant='side'
    elif settings.get('版式')=='全幅效果图': variant='top'
    view=page.get('view') or (image or {}).get('alt') or page.get('title')
    focus=page.get('focus') or page.get('conclusion') or '待补充'
    body=f'''<div class="render-stage {variant} report-render"><div class="render-photo" data-anim="img">{img(image,copier)}<div class="chrome-min render-chrome"><div class="l">DESIGN DISPLAY · RENDERING</div></div></div><div class="render-info" data-anim="kpi"><div><div class="t-meta">{esc(page.get('titleEn') or 'DESIGN DISPLAY')}</div><h2>{esc(page.get('title'))}</h2><p>{esc(page.get('conclusion'))}</p></div><div class="render-meta"><div><span>VIEW</span><strong>{esc(view)}</strong></div><div><span>FOCUS</span><strong>{esc(focus)}</strong></div></div></div>'''
    return section(page,number,total,body+'</div>',classes='dark',motion='image-hero',bare=True)


def render_concept(page, number, total, copier):
    settings=page.get('settings') or {}
    title=page.get('title','')
    lines=settings.get('titleLines') or [x.strip() for x in re.split('[，,]',title)]
    compact=re.sub(r'\s+','',title)
    if len(lines)==1 and len(compact)==8: lines=[compact[:4],compact[4:]]
    safe=settings.get('safeArea') or {}
    style=';'.join(f'{key}:{_css_length(safe.get(key),default)}' for key,default in [('left','5vw'),('top','19vh'),('width','36vw')])
    copy_chrome = page_chrome(number, total, "", page=page) if has_body_headings(page) else ""
    legacy_chrome = '' if copy_chrome else '<div class="chrome-min concept-chrome"><div class="l">DESIGN CONCEPT</div></div>'
    body=f'''<div class="concept-hero light-concept"><div class="concept-image">{img(first_image(page),copier)}</div><div class="concept-shade"></div>{legacy_chrome}<div class="concept-copy" style="{esc(style)}">{copy_chrome}{section_heading(page, 'DESIGN CONCEPT' if copy_chrome else '')}<h2>{''.join('<span>'+esc(x)+'</span>' for x in lines)}</h2>{paragraphs(page.get('conclusion') or page.get('body',''))}</div></div>'''
    return section(page,number,total,body,bare=True)


def render_design_thinking(page, number, total, copier):
    settings=page.get('settings') or {}
    image=first_image(page)
    ratio=(image or {}).get('aspectRatio')
    if not ratio and (image or {}).get('resolved') and Path(image['resolved']).is_file():
        w,h=image_size(Path(image['resolved']))
        ratio=w/h if w and h else None
    variables=[f'--analysis-ratio:{float(ratio or 1.414):.6g}']
    safe=settings.get('safeArea') or {}
    # Explicit legacy anchors are supported; absence means the approved centered header.
    anchor=settings.get('textAnchor','')
    if not safe and any(x in anchor for x in ('左','右')):
        safe={'left':'5vw' if '左' in anchor else '57vw','top':'60vh' if '下' in anchor else '12vh','width':'38vw'}
    profiles=[(safe,'',settings.get('copyTop'),'5vh'),
              (settings.get('safeAreaMobile') or {},'-mobile',settings.get('copyTopMobile'),'7.4vh'),
              (settings.get('safeAreaLandscape') or {},'-landscape',settings.get('copyTopLandscape'),'6.2vh')]
    for area,suffix,top,fallback in profiles:
        variables.append(f'--analysis-copy-top{suffix}:{_css_length(area.get("top") or top,fallback)}')
        if area.get('left'):
            variables.extend([f'--thought{suffix}-left:{_css_length(area["left"],"50%")}',f'--thought{suffix}-translate:0'])
        if area.get('width'):variables.append(f'--thought{suffix}-width:{_css_length(area["width"],"80vw")}')
    color=settings.get('textColor','')
    if re.fullmatch(r'#[0-9a-fA-F]{6}',color):variables.append(f'--thought-title-color:{color}')
    chapter = has_body_headings(page)
    chrome = page_chrome(number, total, 'SITE INTERPRETATION', page=page)
    title = f"<h2>{esc(page.get('title'))}</h2>"
    if chapter:
        header = chrome + section_heading(page, 'DESIGN THINKING') + title
        outer_chrome, copy_header = '', f'<div class="thought-heading">{header}</div>'
    else:
        label = esc(page.get('titleEn') or 'DESIGN THINKING')
        outer_chrome, copy_header = chrome, f'<div class="note-index">{label}</div>{title}'
    body=f'''<figure class="source-analysis full-analysis-hero analysis-thought-page report-thought" style="{esc(';'.join(variables))}"><div class="analysis-image-plane">{img(image,copier,'draggable="false"')}</div>{outer_chrome}<figcaption class="analysis-thought-copy" data-anim="title">{copy_header}<p>{esc(page.get('conclusion') or page.get('body'))}</p></figcaption></figure>'''
    return section(page,number,total,body,bare=True)


def render_case(page, number, total, copier):
    images=page.get('images',[])[:4]
    grid='four' if len(images)==4 else 'three'
    body=heading(page,'REFERENCE PROJECT')+f'<div class="case-layout" data-anim="up"><div class="case-grid {grid}">{"".join("<figure>"+img(x,copier)+"</figure>" for x in images)}</div><aside class="case-note"><div class="note-index">DESIGN LESSON</div><h3>{esc(page.get("conclusion") or page.get("title"))}</h3>{paragraphs(page.get("body",""))}</aside></div>'
    return section(page,number,total,body,label='CASE STUDY')


def render_vision(page, number, total, copier):
    cards=page.get('cards') or []
    images=page.get('images') or []
    points=split_points(page.get('body',''),4)
    count=3 if page.get('type')=='vision3' else 4
    figures=[]
    for i,item in enumerate(images[:count]):
        card=cards[i] if i<len(cards) else {}
        figures.append(f'<figure>{img(item,copier,"data-anim=\"vision-image\"")}<figcaption data-anim="vision-caption"><span>{i+1:02d}</span><h3>{esc(card.get("title") or item.get("alt"))}</h3><p>{esc(card.get("body") or (points[i] if i<len(points) else ""))}</p><em>{esc(card.get("titleEn"))}</em></figcaption></figure>')
    copy_chrome = page_chrome(number, total, "", page=page) if has_body_headings(page) else ""
    legacy_chrome = '' if copy_chrome else '<div class="chrome-min concept-chrome"><div class="l">DESIGN VISION</div></div>'
    copy_meta = section_heading(page, 'DESIGN VISION') if copy_chrome else '<div class="t-meta">DESIGN VISION</div>'
    body=f'<div class="vision-reframe"><div class="vision-reframe-copy" data-anim="head">{copy_chrome}{copy_meta}<h2>{esc(page.get("title"))}</h2><p>{esc(page.get("conclusion"))}</p></div><div class="vision-reframe-grid" style="--vision-columns:{max(1,len(figures))}">{"".join(figures)}</div>{legacy_chrome}</div>'
    return section(page,number,total,body,classes='light vision-paper',motion='vision-stack',bare=True)


METRIC_EN={'总用地面积':'SITE AREA','用地面积':'SITE AREA','总建筑面积':'TOTAL GFA','容积率':'FAR','建筑高度':'HEIGHT'}


def metric_parts(item):
    # Extract a displayed unit without recalculating, rounding or adding a unit.
    value=str(item.get('value',''))
    unit=str(item.get('unit',''))
    if not unit:
        match=re.fullmatch(r'(.*?)(\s*(?:m²|m2|㎡|平方米|亿元|万元|米|m|M²|M|%|层|个))',value)
        if match: value,unit=match.group(1),match.group(2).strip()
    return value,unit


def metric_cards(metrics):
    out=[]
    for item in metrics:
        value,unit=metric_parts(item)
        out.append(f'<div class="plan-kpi"><div><div class="zh">{esc(item.get("label"))}</div><span class="en">{esc(item.get("labelEn") or METRIC_EN.get(item.get("label"),""))}</span></div><div class="value"><strong>{esc(value)}</strong><span class="unit">{esc(unit)}</span></div></div>')
    return ''.join(out)


def table_markup(table, css='technical-index-table'):
    headers=table.get('headers') or []
    def cell(value,tag,scope='',semantic=''):
        data=value if isinstance(value,dict) else {'value':value}
        text=str(data.get('value',''))
        attr=''.join(f' {key}="{max(1,int(data[key]))}"' for key in ('rowspan','colspan') if data.get(key))
        if scope: attr+=f' scope="{scope}"'
        kind='is-number' if re.fullmatch(r'[\d,.≤≥<>%+−/—–\s-]+',text) else 'is-text'
        return f'<{tag}{attr} class="{kind} {semantic}">{esc(text)}</{tag}>'
    col_count=sum(int(x.get('colspan',1)) if isinstance(x,dict) else 1 for x in headers)
    def cell_value(x): return str(x.get('value','') if isinstance(x,dict) else x)
    labels=[cell_value(x) for x in headers]
    spans={}
    rows=[]
    for ri,row in enumerate(table.get('rows',[])):
        column=0;cells=[]
        for x in row:
            while spans.get(column,0)>ri:column+=1
            label=labels[column] if column<len(labels) else ''
            semantic='value' if label in {'方案值','数值','数额','费用（亿）'} else 'condition' if '条件' in label else 'unit-note' if '备注' in label or '单位' in label else ''
            tag='th' if label in {'指标','指标名称','项目名称'} else 'td'
            cells.append(cell(x,tag,'row' if tag=='th' else '',semantic))
            rs=int(x.get('rowspan',1)) if isinstance(x,dict) else 1
            cs=int(x.get('colspan',1)) if isinstance(x,dict) else 1
            for ci in range(column,column+cs):spans[ci]=ri+rs
            column+=cs
        major=any(cell_value(x)=='总建筑面积' for x in row)
        rows.append('<tr'+(' class="row-major"' if major else '')+'>'+''.join(cells)+'</tr>')
    rows=''.join(rows)
    return f'<table class="{css}"><colgroup>{"<col>"*col_count}</colgroup><thead><tr>{"".join(cell(x,"th","col") for x in headers)}</tr></thead><tbody>{rows}</tbody></table>'


def render_masterplan(page, number, total, copier):
    metrics=page.get('metrics') or []
    preferred=[x for key in ['总用地面积','总建筑面积','容积率','建筑高度'] for x in metrics if x.get('label')==key]
    headlines=preferred or metrics[:4]
    table=page.get('table')
    if table and not headlines:
        headers=[str(x.get('value','') if isinstance(x,dict) else x) for x in table.get('headers',[])]
        names=next((i for i,x in enumerate(headers) if x in {'指标','指标名称','项目'}),None)
        values=next((i for i,x in enumerate(headers) if x in {'方案值','数值','设计值'}),None)
        if names is not None and values is not None:
            # Only derive unmerged, explicitly labeled values; never select a planning limit.
            for row in table.get('rows',[]):
                if len(row)!=len(headers):continue
                value=lambda x: x.get('value','') if isinstance(x,dict) else x
                label=str(value(row[names]))
                if label in METRIC_EN:headlines.append({'label':label,'value':value(row[values])})
            headlines=headlines[:4]
    if not table and metrics:
        table={'headers':['指标','方案值','单位'],'rows':[[x.get('label'),*metric_parts(x)] for x in metrics]}
    native=''
    if table:
        native=f'<div class="technical-index-panel" data-tech-index-scroll data-table-scroll tabindex="0" role="region" aria-label="{esc(page.get("title"))}经济技术指标"><div class="technical-index-heading"><strong>{esc(table.get("title") or "经济技术指标")}</strong><span>TECHNICAL INDEX</span></div>{table_markup(table)}</div>'
    notes=page.get('points') or split_points(page.get('conclusion') or page.get('body',''),3)
    note_html='<div class="plan-notes" data-anim="body">'+''.join(f'<p>{esc(x)}</p>' for x in notes)+'</div>' if notes else ''
    classes=(' has-table' if native else '')+(' has-notes' if notes else '')+(' has-kpis' if headlines else '')
    label='PLANNING CONDITIONS' if page.get('type')=='planning' else 'MASTERPLAN · TECHNICAL INDEX'
    body=heading(page,label)+f'''<div class="plan-grid report-plan-grid{classes}" data-anim="up"><figure class="plan-figure" data-static-map>{img(first_image(page),copier,'draggable="false"')}<div class="map-controls" aria-label="图纸控制"><button class="map-control" type="button" data-map-action="in" aria-label="放大">+</button><button class="map-control" type="button" data-map-action="out" aria-label="缩小">−</button><button class="map-control" type="button" data-map-action="drag" aria-pressed="false">DRAG</button></div></figure><div class="plan-side">{('<div class="plan-kpis compact-kpis">'+metric_cards(headlines)+'</div>') if headlines else ''}{note_html}{native}</div></div>'''
    return section(page,number,total,body,classes='grey',label=label)


def render_planning(page, number, total, copier):
    if page.get('table'):
        return render_masterplan(page, number, total, copier)
    metrics=[]
    for x in page.get('metrics',[])[:6]:
        value,unit=metric_parts(x)
        metrics.append(f'<div><span>{esc(x.get("label"))}</span><strong>{esc(value)}</strong><em>{esc(unit)}</em></div>')
    points=page.get('points') or split_points(page.get('body',''),6)
    body=heading(page,'PLANNING CONDITIONS')+f'<div class="metric-layout planning-reframe" data-anim="up"><figure class="source-analysis report-analysis-image">{img(first_image(page),copier)}</figure><aside class="metric-side"><div class="metric-grid">{"".join(metrics)}</div><div class="constraint-list">{"".join("<p><span>"+esc(x)+"</span></p>" for x in points)}</div></aside></div>'
    return section(page,number,total,body,classes='grey',label='DESIGN DISPLAY · PLANNING')


def render_comparison(page, number, total, copier):
    figures=[]
    for i,item in enumerate(page.get('images',[])[:2],1):
        figures.append(f'<figure><div class="compare-media">{img(item,copier)}</div><figcaption><div><b>{esc(item.get("alt"))}</b><em>SCHEME {i:02d}</em></div></figcaption></figure>')
    body=heading(page,'DESIGN ALTERNATIVES')+f'<div class="compare-grid equalized" data-anim="up">{"".join(figures)}</div>'
    return section(page,number,total,body,classes='dark',label='SCHEME COMPARISON')


def render_table(page, number, total):
    tables=page.get('tables') or ([page['table']] if page.get('table') else [])
    finance=page.get('type')=='finance'
    sheets=''.join(f'<div class="estimate-block{(" balance" if finance and re.search("资金平衡|收支平衡", t.get("title", "")) else "")}"><div class="estimate-section-title">{esc(t.get("title") or page.get("title"))}</div>{table_markup(t,"estimate-table" if finance else "technical-index-table")}'+paragraphs(t.get('notes',''),'estimate-note')+'</div>' for t in tables)
    if not sheets: sheets='<p class="table-pending">待补充：请转换并核对所提供的指标表。</p>'
    metrics=page.get('metrics') or []
    summary_cards=[]
    for metric in metrics[:4]:
        value,unit=metric_parts(metric)
        summary_cards.append(f'<div class="finance-kpi"><span>{esc(metric.get("label"))}</span><strong>{esc(value)}</strong><em>{esc(unit)}</em></div>')
    summary=(''.join(summary_cards) if finance else metric_cards(metrics[:4]))+paragraphs(page.get('conclusion',''))
    body=heading(page,'FINANCIAL ESTIMATE' if finance else 'TECHNICAL INDEX')+f'<div class="finance-layout report-table-layout{(" has-summary" if summary else "")}"><div class="estimate-sheet" data-table-scroll tabindex="0" role="region" aria-label="{esc(page.get("title"))}">{sheets}</div>'+ (f'<aside class="finance-summary">{summary}</aside>' if summary else '')+'</div>'
    return section(page,number,total,body,classes='grey',label='FINANCIAL ESTIMATE' if finance else 'TECHNICAL INDEX')


def render_closing(page, number, total, copier, project):
    date=project.get('date')
    date_text=datetime.now().strftime('%Y.%m') if not date or str(date).lower()=='auto' else str(date)
    logo=img(page['logoAsset'],copier) if page.get('logoAsset') else ''
    body=f'<div class="closing-page"><canvas class="ascii-bg" aria-hidden="true"></canvas><div class="closing-meta">{esc(project.get("phase_en"))} · {esc(project.get("location_en"))}</div><div class="closing-main" data-anim="title"><h2>感谢聆听</h2><p>{esc(project.get("project_name_zh"))} · {esc(project.get("phase_zh"))}</p></div><div class="closing-brand"><span>{esc(date_text)}</span>{logo}</div></div>'
    return section(page,number,total,body,classes='accent',layout='S01',bare=True)
