"""Bind page-local analysis sources. No presentation files or remote APIs required."""
from __future__ import annotations
import re
from pathlib import Path
from diagram_layers import PROFILES, VECTOR, coverage, extract, fingerprint, safe_svg, decide
from report_components import esc
from report_templates import section, heading, paragraphs

ASSET=Path(__file__).resolve().parents[1]/'assets'
MODES=set(PROFILES) | {'先期招商','分期实施','材料标注'}
ALIASES={'先期招商':'phase','分期实施':'phase','材料标注':'materials'}

def options(settings):
    layout=settings.get('版式','')
    motion=settings.get('动效','')
    if layout in ('分析图','单图分析','自动','左图右文','') and motion in MODES:
        settings['版式']=motion

def numbers(items,cast=int):
    return [cast(v) for v in re.split(r'[,，\s]+',str(items).strip()) if v]

def item(path,label):
    return dict(alt=label,target=path.name,resolved=str(path.resolve()),exists=path.is_file(),remote=False)

def sources(images,links,blocks,folder):
    from project_model import resolve_target
    entries=list(images)
    if not entries:
        entries=[a for a in links if Path(a['target'].partition('#')[0]).suffix.lower() in ('.pdf','.ai','.svg','.png','.jpg','.jpeg','.webp')]
    if not entries:
        for block in blocks:
            for k,v in block.get('directives',{}).items():
                if re.fullmatch(r'(?:图纸|底图|图片|原图)\d*',k) and re.search(r'\.(?:ai|pdf|png|jpg|jpeg|webp|svg)$',v,re.I):
                    _,path,remote=resolve_target(folder/'outline.md',v)
                    if not remote:
                        entries.append(item(path,path.stem))
    return entries

def prepare(page,cache):
    cfg=page['settings']
    view=cfg['版式']
    mode=PROFILES.get(view,ALIASES.get(view))
    if not mode:
        return []
    if cfg.get('动效') in MODES:
        mode=PROFILES.get(cfg['动效'],ALIASES.get(cfg['动效']))
    if cfg.get('动效')=='自动':
        mode=decide('auto',page['title'])
    docs=page['images']
    paths=[Path(a.get('resolved') or '') for a in docs]
    if not docs or any(not f.is_file() for f in paths):
        raise ValueError('分析图需要本地源文件。')
    if mode=='plan' and paths[0].suffix.lower() not in ('.ai','.pdf') and cfg.get('首图')!='底图':
        # Preserve the existing all-complete raster layout list and its first option.
        return []
    if mode in VECTOR and cfg.get('初始显示')=='底图' and cfg.get('切换按钮')=='隐藏':
        raise ValueError('初始仅显示底图时，请保留分析开关。')
    notes=[]
    data=dict(mode=mode)
    labels=[]
    data['inputs']=[dict(path=str(p),sha=fingerprint(p)) for p in paths]
    if paths[0].suffix.lower() in ('.ai','.pdf'):
        if len(paths)>1 and mode!='plan':
            raise ValueError('一个动效组使用一张主图；多个分户图纸请选分户平面。')
        states=[]
        for j,path in enumerate(paths):
            out,info,_=extract(path,cache,mode,int(cfg.get('源页',1)),float(cfg.get('倍率',1.6)),
                               int(cfg.get('底图截止',0)),numbers(cfg.get('阶段截止','')),numbers(cfg.get('材料分界',''),float))
            notes.extend(info['warnings'])
            if j==0:
                data['ratio']=info['ratio']
                states.append(item(out/info['base'],'底图'))
                if info.get('vector'):
                    data['vector']=str(out/info['vector'])
                if mode in ('phase','materials'):
                    data['states']=info['states']
                    for k,layer in enumerate(info['states']):
                        states.append(item(out/layer['file'],f'步骤 {k+1}'))
                if mode=='phase':
                    continue
            elif abs(data['ratio']-info['ratio'])>.002:
                raise ValueError('分户图纸画幅不同，请先按原始坐标对齐。')
            if j and mode=='plan' and cfg.get('对位核实')!='已核实':
                from PIL import Image, ImageChops
                with Image.open(states[0]['resolved']) as first, Image.open(out/info['base']) as other:
                    delta=ImageChops.difference(first.convert('L'),other.convert('L')) if first.size==other.size else None
                    if delta is None or sum(delta.histogram()[22:])>.03*first.width*first.height:
                        notes.append(f'方案 {j+1} 底图差异较大，请核对轴网和边界，或提供已配准的完整图。')
            states.append(item(out/info['full'],docs[j].get('alt') or f'方案 {j+1}'))
        page['images']=states
    elif mode in VECTOR and len(paths)==3 and paths[2].suffix.lower()=='.svg':
        data['vector']=str(paths[2])
        page['images']=docs[:2]
    elif mode=='materials':
        raise ValueError('材料分析需要含独立底图的 PDF/AI 画稿。')
    elif mode in VECTOR:
        raise ValueError('矢量动效需要可分层 PDF/AI，或底图、完整图及同坐标的前景 SVG。')
    else:
        if len(paths)<2:
            raise ValueError('单张合成图无法还原底图。需提供分层 PDF/AI 或底图和完成图。')
        if mode=='phase':
            data['states']=[dict(bounds=coverage(a,b)) for a,b in zip(paths,paths[1:])]
    if 'vector' in data:
        vector=Path(data['vector'])
        data['vectorHash']=fingerprint(vector)
        svg=safe_svg(vector.read_text('utf-8-sig'),'test-')
    if 'ratio' not in data:
        from PIL import Image
        for state in page['images']:
            with Image.open(state['resolved']) as im:
                ratio=im.width/im.height
                if abs(data.setdefault('ratio',ratio)-ratio)>.002:
                    raise ValueError('底图和标注画幅不一致。')
    if 'vector' in data:
        from xml.etree import ElementTree
        coords=numbers(ElementTree.fromstring(svg).get('viewBox'),float)
        if len(coords)!=4 or min(coords[2:])<=0 or abs(data['ratio']-coords[2]/coords[3])>.002:
            raise ValueError('前景 SVG 和底图画幅不一致。')
    if mode=='phase' and cfg.get('分区标注'):
        for chunk in re.split(r'[；;]',cfg['分区标注']):
            name,pos=chunk.rsplit('@',1)
            xy=numbers(pos,float)
            if len(xy)!=2 or not all(0<=v<=100 for v in xy):
                raise ValueError('标注格式为 名称@横向百分数,纵向百分数')
            labels.append([name,*xy])
        if len(labels)!=len(data['states']):
            raise ValueError('分区标注数量应与累计阶段数一致')
        data['labels']=labels
    if mode=='plan' and cfg.get('方案名称'):
        names=re.split('[,，]',cfg['方案名称'])
        if len(names)!=len(page['images'])-1:
            raise ValueError('方案名称数量不符。')
        for a,name in zip(page['images'][1:],names):
            a['alt']=name.strip()
    if mode in ('plan','wipe') and cfg.get('切换按钮')!='隐藏':
        labels=[a.get('alt','').strip() for a in page['images'][int(mode=='plan'):]]
        if '' in labels or len(labels)!=len(set(labels)):
            raise ValueError('请为各图件指定互不重复的状态名称。')
    data['outputs']=[fingerprint(Path(a['resolved'])) for a in page['images']]
    page['diagram']=data
    return list(dict.fromkeys(notes))

def verify(page):
    meta=page['diagram']
    if any(not Path(a['path']).is_file() or fingerprint(Path(a['path']))!=a['sha'] for a in meta['inputs']):
        raise ValueError('分析源图已变化，请重新 prepare 并复核图层。')
    if [fingerprint(Path(a['resolved'])) for a in page['images']]!=meta['outputs']:
        raise ValueError('分析图缓存已变化，请复核后再生成。')
    if meta.get('vector') and fingerprint(Path(meta['vector']))!=meta['vectorHash']:
        raise ValueError('前景 SVG 已变化，请重新 prepare。')

def render(page,number,total,copier):
    meta=page['diagram']
    mode=meta['mode']
    cfg=page['settings']
    pics=page['images']
    files=[esc(copier.copy(x)) for x in pics]
    def image(n,role,style=''):
        return f'<img class="da-{role}" src="{files[n]}" alt="{esc(pics[n]["alt"])}" style="{style}" draggable="false" decoding="async">'
    layers=[image(0,'base')]
    controls=[]
    if mode in VECTOR:
        svg=Path(meta['vector']).read_text('utf-8-sig')
        layers.extend([image(1,'reference'),safe_svg(svg,f'da{number}-')])
        controls.append('<button type="button" data-da-toggle aria-pressed="true">显示分析</button>')
    elif mode=='materials':
        for k,layer in enumerate(meta['states']):
            style=f'--delay:{.18+k*.48:.3f}s;left:{100*layer["left"]:.6f}%;width:{100*layer["width"]:.6f}%'
            layers.append(image(k+1,'material',style))
        layers.append(image(-1,'reference'))
    elif mode=='phase':
        for k,layer in enumerate(meta['states']):
            x,r=layer['bounds']
            d=.32+k*1.52
            layers.append(image(k+1,'phase',f'--delay:{d:.2f}s;--left:{x}%;--right:{r}%'))
        for k,(label,x,y) in enumerate(meta.get('labels',[])):
            color=['#d21421','#1683c0','#087239','#864819'][k%4]
            safe='<br>'.join(esc(l) for l in label.split('|'))
            layers.append(f'<span class="da-caption" style="left:{x}%;top:{y}%;--delay:{.97+k*1.52:.2f}s;--ink:{color}">{safe}</span>')
    else:
        for k in range(1,len(pics)):
            layers.append(image(k,'plate',f'--delay:{.3+1.55*(k-1):.2f}s'))
        first=1 if mode=='plan' else 0
        visible=mode=='wipe' or len(pics)>2
        if visible:
            for i in range(first,len(pics)):
                initial=(i==1 if mode=='plan' else i==len(pics)-1)
                controls.append(f'<button type="button" aria-pressed="{str(initial).lower()}" data-da-select="{i}">{esc(pics[i]["alt"])}</button>')
    if cfg.get('切换按钮')=='隐藏' and mode!='plan':
        controls=[]
    final=1 if mode=='plan' else len(files)-1
    auto='off' if cfg.get('初始显示')=='底图' and mode in VECTOR else 'on'
    if auto=='off':
        controls=[c.replace('aria-pressed="true"','aria-pressed="false"') for c in controls]
    art=f'''<div class="da-stage" data-profile="{mode}" data-auto="{auto}" data-layers="{auto}" data-finish="{final}">
      <div class="da-fit"><div class="da-frame" style="--ratio:{meta['ratio']:.8f}">{''.join(layers)}</div></div>
      <div class="da-controls">{''.join(controls)}</div></div>'''
    title=heading(page,'DESIGN ANALYSIS')
    note=f'<aside class="analysis-note"><div class="note-index">KEY FINDING</div><h3>{esc(page.get("conclusion") or page["title"])}</h3>{paragraphs(page.get("body",""),"detail")}</aside>'
    if mode=='materials' or cfg.get('图面')=='通栏':
        body=title+f'<div class="da-wide"><h3>{esc(page.get("conclusion",""))}</h3>{art}{paragraphs(page.get("body",""),"detail")}</div>'
    else:
        body=title+f'<div class="report-analysis-layout">{art}{note}</div>'
    return section(page,number,total,body,label="DESIGN ANALYSIS")

