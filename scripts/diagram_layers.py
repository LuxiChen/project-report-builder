"""Local PDF / Illustrator artwork separation for architectural analysis pages."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

PROFILES = {'分层分析':'wipe','规划结构':'structure','功能分区':'zones','道路分级':'roads',
            '交通流线':'traffic','货物流线':'freight','人客流线':'pedestrians','分期策略':'phase',
            '材料分析':'materials','分户平面':'plan'}
VECTOR = {'structure','zones','roads','traffic','freight','pedestrians'}
CALL = re.compile(rb'/([A-Za-z0-9_.#-]+)\s+Do(?=\s|/|$)')
VERSION = 1

def fingerprint(path):
    h=hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(1<<20), b''):
            h.update(chunk)
    return h.hexdigest()

def decide(mode, title):
    if mode!='auto':
        return mode
    if '先期招商' in title or '分期实施' in title:
        return 'phase'
    if '材料标注' in title:
        return 'materials'
    if '物业类别' in title:
        return 'zones'
    for name,profile in PROFILES.items():
        if name in title and profile not in ('wipe','traffic'):
            return profile
    return 'traffic' if '流线' in title else 'wipe'

def pdf_module():
    try:
        import pymupdf
        return pymupdf
    except ImportError as exc:
        raise ValueError('分离 PDF 图层需要 PyMuPDF。也可以提供对齐的底图和标注完成图。') from exc

def safe_svg(data, prefix):
    """Only static drawing primitives and self-contained bitmap/fragment references."""
    if len(data)>8_000_000 or re.search(r'<!DOCTYPE|<!ENTITY',data,re.I):
        raise ValueError('SVG exceeds the static drawing profile')
    root=ET.fromstring(data)
    tags=set('svg defs path rect g clipPath mask use text tspan circle ellipse line polyline polygon image pattern linearGradient radialGradient stop title desc symbol'.split())
    for el in root.iter():
        el.tag=el.tag.split('}')[-1]
        if el.tag not in tags:
            raise ValueError('Unsupported SVG element '+el.tag)
        for attr,v in list(el.attrib.items()):
            key=attr.split('}')[-1]
            if key.lower().startswith('on') or key.lower() in ('style','src','base','class') or '\\' in v:
                raise ValueError('Unsupported SVG attribute '+key)
            if key=='id':
                if not re.fullmatch(r'[\w.-]+',v):
                    raise ValueError('Invalid vector ID')
                v=prefix+v
            if key.lower() in ('href','id') and key!=key.lower():
                raise ValueError('Invalid vector attribute')
            if key=='href':
                if v.startswith('#'):
                    v='#'+prefix+v[1:]
                elif el.tag!='image' or not re.fullmatch(r'data:image/(?:png|jpeg|webp);base64,[a-zA-Z0-9+/=\s]+',v):
                    raise ValueError('External vector resource')
            if 'url(' in v.lower():
                if not re.fullmatch(r'url\(#[\w.-]+\)',v):
                    raise ValueError('Nonlocal SVG paint')
                v='url(#'+prefix+v[5:]
            del el.attrib[attr]
            el.set(key,v)
    if root.tag!='svg' or 'viewBox' not in root.attrib:
        raise ValueError('Missing SVG viewBox')
    root.attrib.pop('width',None)
    root.attrib.pop('height',None)
    root.set('class','da-vector')
    root.set('aria-hidden','true')
    root.set('preserveAspectRatio','none')
    return ET.tostring(root,encoding='unicode')

def coverage(a,b):
    from PIL import Image, ImageChops
    with Image.open(a) as x, Image.open(b) as y:
        if x.size!=y.size:
            raise ValueError('State frames are not aligned')
        diff=ImageChops.difference(x.convert('RGB'),y.convert('RGB')).convert('L')
        bounds=diff.point([0]*4+[255]*252).getbbox()
        if not bounds:
            raise ValueError('No separate visible annotation was found')
        return [round(100*bounds[0]/x.width,4),round(100*(1-bounds[2]/x.width),4)]

def index_of(raw, markers, ordinal):
    if ordinal<1 or ordinal>len(markers):
        raise ValueError(f'底图或分段编号 {ordinal} 超出对象范围 1–{len(markers)}')
    return markers[ordinal-1].end()

def _render(src,out,mode,number,scale,base,steps,parts):
    fitz=pdf_module()
    with fitz.open(src) as doc:
        if not doc.is_pdf or doc.needs_pass or number<1 or number>len(doc):
            raise ValueError('需可读的 PDF 或含 PDF 兼容内容的 AI 文件和有效页号')
        p=doc[number-1]
        if p.rect.width*p.rect.height*scale**2>52_000_000:
            raise ValueError('页面过大，请调低输出倍率')
        matrix=fitz.Matrix(scale,scale)
        info={'mode':mode,'source':src.name,'page':number,'ratio':p.rect.width/p.rect.height,
              'base':'base.png','full':'full.png','states':[],'warnings':[]}
        p.get_pixmap(matrix=matrix).save(str(out/'full.png'))
        p.clean_contents()
        raw=p.read_contents()
        refs=list(CALL.finditer(raw))
        if not refs:
            raise ValueError('未检测到底图对象，不能从扁平图推断分层。请提供底图及完整图。')
        if base==0:
            # A leading placed illustration or plan is the normal Illustrator export.
            base=1
            if re.search(rb'(?:\sBT\b|\s(?:S|f\*?|B\*?)\s)',raw[:refs[0].start()]):
                info['warnings'].append('首个置入对象之前有可见图元，请复核底图分界。')
        cut=index_of(raw,refs,base)
        info['objects']=len(refs)
        info['baseEnd']=base
        xref=p.get_contents()[0]
        def switch(content):
            doc.update_stream(xref,content)
        def prefix(pos):
            # End only at a complete Do operation. Balance open save/marked-content scopes.
            head=raw[:pos]
            stack=[]
            for op in re.findall(rb'(?<![^\s])(?:q|Q|BDC|BMC|EMC)(?=[\s/]|$)',head):
                if op in (b'q',b'BDC',b'BMC'):
                    stack.append(b'Q' if op==b'q' else b'EMC')
                elif op in stack:
                    stack.pop(len(stack)-1-stack[::-1].index(op))
            return head+b'\n'+b' '.join(reversed(stack))
        switch(prefix(cut))
        pix=p.get_pixmap(matrix=matrix)
        pix.save(str(out/'base.png'))
        if pix.color_topusage()[0]>.9999:
            raise ValueError('底图为空白，请指定正确的底图分界或提供已分离图件。')
        coverage(out/'base.png',out/'full.png')
        # Remove only the base's paint call. Retain the graphics state and clipping.
        overlay=raw[:refs[0].start()]+raw[refs[0].end():]
        if mode in VECTOR or mode=='materials':
            if base!=1:
                raise ValueError('矢量和材料模式需要单个首置底图对象或预分层的文件。')
            switch(overlay)
        if mode in VECTOR:
            if len(p.get_drawings())>1100:
                raise ValueError('前景图元过多，需核实分组或使用分层分析模式。')
            svg=p.get_svg_image(text_as_path=1)
            safe_svg(svg,'test-')
            (out/'paths.svg').write_text(svg,encoding='utf8')
            info['vector']='paths.svg'
        if mode=='materials':
            # Render the leader, sample and caption as a single transparent strip per material.
            from PIL import Image
            layer=p.get_pixmap(matrix=matrix,alpha=True)
            alpha=Image.frombytes('RGBA',(layer.width,layer.height),layer.samples).getchannel('A')
            xs=alpha.getprojection()[0]
            runs=[(m.start(),m.end()) for m in re.finditer(b'\1+',bytes(xs))]
            spans=[]
            for l,r in runs:
                if spans and l-spans[-1][1]<layer.width*.024:
                    spans[-1][1]=r
                else:
                    spans.append([l,r])
            if parts:
                if sorted(set(parts))!=parts or not all(0<x<100 for x in parts):
                    raise ValueError('材料分界应按从左到右的百分数提供')
                edges=[0]+[round(x*layer.width/100) for x in parts]+[layer.width]
            else:
                edges=[0]+[(a[1]+b[0])//2 for a,b in zip(spans,spans[1:])]+[layer.width]
            if not 3<=len(edges)<=13:
                raise ValueError('材料分组不明确，请按横向百分比指定材料分界。')
            for k,(l,r) in enumerate(zip(edges,edges[1:])):
                clip=fitz.Rect(l/scale,0,r/scale,p.rect.height)
                pic=p.get_pixmap(matrix=matrix,alpha=True,clip=clip)
                name=f'material-{k+1}.png'
                pic.save(str(out/name))
                info['states'].append(dict(file=name,left=pic.x/layer.width,width=pic.width/layer.width))
        if mode=='phase':
            # Choose intermediate plate boundaries only from verified form order.
            if not steps:
                candidates=[i for i,m in enumerate(refs,1) if i>base and
                            re.match(rb'Fm\d+$',m[1]) and re.search(rb'\bd\b',raw[m.end():refs[i].start() if i<len(refs) else None])]
                # A following optional-content group commonly holds shared annotations.
                if len(candidates)>2:
                    sections=[raw[:refs[i-1].start()].count(b'BDC') for i in candidates]
                    if sections[0]==sections[1]:
                        candidates=[i for i,g in zip(candidates,sections) if g==sections[0]]
                if len(candidates)>=2:
                    steps=candidates[:-1]
                    info['warnings'].append('已按带边界线的置入对象推测阶段顺序，请核实分段及先后关系。')
                else:
                    raise ValueError('需明确阶段分界。指定每个中间阶段最后一个置入对象的序号，或提供累计状态图。')
            if sorted(set(steps))!=steps or not all(base<x<len(refs) for x in steps):
                raise ValueError('阶段分界应严格递增且位于底图与末个置入对象之间')
            previous='base.png'
            for k,num in enumerate(steps+[None]):
                file='full.png'
                if num is not None:
                    end=refs[num].start()
                    # Do not include a later optional layer or its clipping/paint prefix.
                    section=raw[refs[num-1].end():end]
                    marker=re.search(rb'\bEMC\s*/OC',section)
                    if marker:
                        end=refs[num-1].end()+marker.start()
                    switch(prefix(end))
                    file=f'step-{k+1}.png'
                    p.get_pixmap(matrix=matrix).save(str(out/file))
                info['states'].append(dict(file=file,bounds=coverage(out/previous,out/file)))
                previous=file
        return info

def extract(source,cache,mode='wipe',number=1,scale=1.6,base=0,steps=None,parts=None):
    from tempfile import TemporaryDirectory
    src=Path(source).resolve()
    cache=Path(cache).resolve()
    if mode not in set(PROFILES.values()) or not (.2<=scale<=5):
        raise ValueError('Invalid analysis profile or scale')
    if src.suffix.lower() not in ('.ai','.pdf') or not src.is_file():
        raise ValueError(f'Missing supplied drawing: {src.name}')
    sig=fingerprint(src)
    options=[VERSION,sig,number,mode,scale,base,steps or [],parts or [],fingerprint(Path(__file__))]
    key=hashlib.sha256(json.dumps(options).encode()).hexdigest()[:24]
    out=cache/key
    record=out/'layers.json'
    if record.is_file():
        meta=json.loads(record.read_text('utf8'))
        if meta.get('fingerprint')==sig and all((out/f).is_file() and fingerprint(out/f)==h for f,h in meta['checksums'].items()):
            return out,meta,True
        raise ValueError('缓存校验不符，请指定新缓存目录或移开损坏的缓存。')
    cache.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=cache) as tmp:
        stage=Path(tmp)/'result'
        stage.mkdir()
        meta=_render(src,stage,mode,number,scale,base,steps or [],parts or [])
        meta['fingerprint']=sig
        meta['checksums']={p.name:fingerprint(p) for p in stage.iterdir()}
        (stage/'layers.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),'utf8')
        stage.rename(out)
    return out,meta,False

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('files',type=Path,nargs='+')
    ap.add_argument('--cache',type=Path,default=Path('diagram-cache'))
    ap.add_argument('--mode',choices=['auto',*sorted(set(PROFILES.values()))],default='auto')
    ap.add_argument('--page',type=int,default=1)
    ap.add_argument('--scale',type=float,default=1.6)
    ap.add_argument('--base',type=int,default=0)
    ap.add_argument('--steps',type=int,nargs='+')
    ap.add_argument('--parts',type=float,nargs='+')
    ap.add_argument('--inspect',action='store_true')
    args=ap.parse_args()
    failed=False
    for path in args.files:
        try:
            if args.inspect:
                with pdf_module().open(path) as doc:
                    if args.page<1 or args.page>len(doc):
                        raise ValueError('源页超出范围')
                    p=doc[args.page-1]
                    p.clean_contents()
                    calls=[x[1].decode() for x in CALL.finditer(p.read_contents())]
                    result=dict(objects=len(calls),order=calls[:40],size=list(p.rect)[2:],ocg=[x['name'] for x in doc.get_ocgs().values()])
            else:
                out,meta,hit=extract(path,args.cache,decide(args.mode,path.stem),args.page,args.scale,args.base,args.steps,args.parts)
                result=dict(mode=meta['mode'],cached=hit,manifest=str(out/'layers.json'),warnings=meta['warnings'])
        except Exception as e:
            result=dict(error=str(e))
            failed=True
        print(json.dumps(dict(file=path.name,**result),ensure_ascii=False))
    return int(failed)

if __name__=='__main__':
    sys.exit(main())

