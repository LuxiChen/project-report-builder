"""Print the saved local report with native text, verify it, then publish the PDF."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
import pymupdf as pdf


STYLE = """
@page { size:20in 11.25in; margin:0 }
html,body {width:100vw!important;height:100vh!important;margin:0!important;
 overflow:hidden!important; print-color-adjust:exact!important;-webkit-print-color-adjust:exact!important}
#chapter-nav,#nav,#presentation-hud,#report-entry,#text-editor,#authoring-bar,
#authoring-return,#preflight-panel,#mobile-image-viewer,.map-controls,.map-mode-tabs,
.review-traffic-control,.review-aerial-control,.da-controls,.report-state-controls,.video-transition,.transition-video,
#deck .slide:not(.active){visibility:hidden!important}
#deck .slide:not(.active) * {visibility:hidden!important}
#deck, #deck .slide, #deck .slide * {animation:none!important;transition:none!important;will-change:auto!important}
#deck .slide.active [data-anim] {opacity:1!important}
#deck .slide.active .da-frame>:is(.da-vector,.da-material){display:none!important}
#deck .slide.active .da-frame>.da-reference,
#deck .slide.active .da-frame>.da-phase,
#deck .slide.active .da-frame>.da-caption,
#deck .slide.active .da-stage[data-profile=wipe] .da-frame>.da-plate:last-child{
 visibility:visible!important;clip-path:none!important;opacity:1!important}
#deck .slide.active .report-states[data-view="分层分析"] .report-state-art img:last-child{
 visibility:visible!important}
#deck .slide.active .report-states[data-view="滑动比选"] .report-state-art img:last-child{
 clip-path:none!important}
#deck .slide.active .pdf-full{clip-path:none!important;opacity:1!important}
#deck .slide.active .review-traffic-draw{opacity:1!important;stroke-dashoffset:0!important}
#deck .slide.active .review-traffic-gate{opacity:1!important;transform:none!important}
#deck .slide.active .report-states[data-view="滑动比选"] .report-state-art img:first-child{
 visibility:hidden!important}
"""

PREPARE = r"""async n=>{
 const all=[...document.querySelectorAll('#deck > .slide')], s=all[n];
 if (!s.classList.contains('active') && typeof go==='function')
    await go(n,{force:true,historyMode:'replace'});
 if (!s.classList.contains('active'))throw Error('Wrong active page '+(n+1));
 for(const button of s.querySelectorAll('.review-traffic-toggle'))
    button.setAttribute('aria-pressed','true');
 for(const box of s.querySelectorAll('.da-stage'))box.dataset.layers='on';
 for(const video of s.querySelectorAll('video'))video.pause();
 const visible=e=>{
   const r=e.getBoundingClientRect(),c=getComputedStyle(e);
   if(!r.width||!r.height||r.right<=0||r.left>=innerWidth||r.bottom<=0||r.top>=innerHeight||
      c.visibility==='hidden'||c.display==='none')return false;
   for(let p=e;p;p=p.parentElement)if(getComputedStyle(p).opacity==='0')return false;
   return true;
 };
 const failed=[];
 await document.fonts.ready;
 const images=[...s.querySelectorAll('img,svg image')].filter(visible);
 await Promise.all(images.map(async e=>{
    let im=e;
    if(e.localName==='image'){im=new Image(); im.src=e.href.baseVal;}
    else im.loading='eager';
    try {await im.decode()}catch{
       failed.push((e.alt||im.src||'image').slice(0,80))
    }
 }));
 if (failed.length)throw Error('Missing images: '+failed.slice(0,3).join(', '));
 for(const a of s.getAnimations({subtree:true})){
    if(Number.isFinite(a.effect?.getComputedTiming().endTime))a.finish();else a.pause();
 }
 await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
 const r=s.getBoundingClientRect();
 if(Math.abs(r.left)>2||Math.abs(r.top)>2||r.width<innerWidth*.95)throw Error('Unexpected slide position');
 const fields=[...s.querySelectorAll('h1,h2,h3,h4,p,th,td,.detail,.toc-sub-link,.da-caption,.plan-kpi,.original-cover-project,.report-chapter-zh')];
 return [...new Set(fields.filter(visible).map(e=>e.innerText.trim()).filter(Boolean))];
}"""


def selected(spec, total):
    if not total:
        raise ValueError('未找到 #deck 下的汇报页。')
    if not spec:
        return list(range(1,total+1))
    pages=[]
    for item in spec.split(','):
        if not re.fullmatch(r'\d+(-\d+)?',item.strip()):
            raise ValueError('页码示例 1,3-5')
        ends=[int(x) for x in item.split('-')]
        if not 1<=ends[0]<=ends[-1]<=total:
            raise ValueError(f'页码超出范围 1–{total}')
        pages.extend(range(ends[0],ends[-1]+1))
    return list(dict.fromkeys(pages))


def read_edits(path):
    if not path:
        return {}
    data=json.loads(path.read_text('utf-8-sig'))
    if not isinstance(data,dict):
        raise ValueError('无效的文案 JSON')
    edits=data.get('content',data)
    if not isinstance(edits,dict) or any(not isinstance(v,str) for v in edits.values()):
        raise ValueError('请使用网页编辑器导出的文案 JSON。')
    return edits


def open_browser(pw, executable, install):
    if executable:
        return pw.chromium.launch(executable_path=str(executable.resolve()),headless=True)
    last=None
    for config in ({'channel':'chrome'},{'channel':'msedge'},{}):
        try:
            return pw.chromium.launch(headless=True,**config)
        except Exception as exc:
            last=exc
    if install:
        subprocess.run([sys.executable,'-m','playwright','install','chromium','--only-shell'],check=True)
        return pw.chromium.launch(headless=True)
    raise RuntimeError('未找到可运行的 Chrome、Edge 或 Chromium。可用 --browser 指定路径，或加 --install-browser 下载。') from last


def add_sheet(doc, raw, size):
    with pdf.open(stream=raw,filetype='pdf') as src:
        if len(src)!=1:
            raise ValueError('每张幻灯片需对应一页 PDF。')
        doc.insert_pdf(src,links=False,annots=False)
    page=doc[-1]
    if size=='a3':
        # Scale the original operators. Do not flatten or convert text to paths.
        width,height=420*72/25.4,297*72/25.4
        w,h=page.rect.width,page.rect.height
        k=min(width/w,height/h)
        x,y=(width-k*w)/2,(height-k*h)/2
        stream=f'q {k:.10f} 0 0 {k:.10f} {x:.6f} {y:.6f} cm\n'.encode()+page.read_contents()+b'\nQ'
        page.set_mediabox(pdf.Rect(0,0,width,height))
        ref=doc.get_new_xref()
        doc.update_object(ref,'<<>>')
        doc.update_stream(ref,stream)
        page.set_contents(ref)


def letters(value):
    return ''.join(c for c in value.casefold() if c.isalnum())


def verify(path, expected, size, base_count=None):
    errors=[]
    total=0
    with pdf.open(path) as doc:
        if len(doc)!=(base_count or len(expected)):
            raise ValueError('PDF 页数与所选页不一致。')
        for i,(number,fields) in enumerate(expected):
            page=doc[number-1 if base_count else i]
            target=(1440,810) if size=='screen' else (420*72/25.4,297*72/25.4)
            if max(abs(page.rect.width-target[0]),abs(page.rect.height-target[1]))>1:
                errors.append(f'第 {number} 页纸张尺寸错误')
            text=page.get_text()
            glyphs=Counter(letters(text))
            total+=sum(glyphs.values())
            if '\ufffd' in text or '\x00' in text:
                errors.append(f'第 {number} 页有无法映射的文字')
            if fields and not page.get_fonts():
                errors.append(f'第 {number} 页没有可用文字字体')
            for field in fields:
                chars=letters(field)
                if not chars:
                    continue
                missing=sum((Counter(chars)-glyphs).values())
                if missing>0:
                    errors.append(f'第 {number} 页缺少文字，检查字体、滚动区域或裁切：{field[:36]}')
                    break
            if not glyphs and not fields:
                print(f'第 {number} 页没有提取到文字，仅保留图面。',file=sys.stderr)
        if not total:
            errors.append('未检出可提取文字，不能交付为文字版。')
    if errors:
        raise ValueError('\n'.join(errors[:8]))
    return total


def merge_updates(base, changes, numbers, count, path):
    """Keep the untouched PDF pages and their original graphics in the output."""
    with pdf.open(base) as original:
        if not original.is_pdf or original.needs_pass or len(original)!=count:
            raise ValueError('原 PDF 与网页页数不一致或文档已加密，请核对后完整导出。')
        if original.get_sigflags()>0:
            raise ValueError('带签名的 PDF 不执行局部替换。')
        for i,n in enumerate(numbers):
            a,b=original[n-1].rect,changes[i].rect
            if abs(a.width-b.width)>1 or abs(a.height-b.height)>1:
                raise ValueError('第 %d 页纸张尺寸与原 PDF 不一致，请确认 --size。'%n)
            original.insert_pdf(changes,from_page=i,to_page=i,start_at=n,links=False,annots=False)
            original.delete_page(n-1)
        original.save(path,garbage=3,deflate=True)


def export(args):
    from playwright.sync_api import sync_playwright
    src=args.site.expanduser().resolve()
    if src.is_dir():
        src=src/'index.html'
    out=args.output.expanduser().resolve()
    if not src.is_file() or src.suffix.lower() not in ('.htm','.html'):
        raise ValueError('请提供本地汇报网页目录或 HTML 文件。')
    if out.suffix.lower()!='.pdf' or out.exists() and not args.overwrite:
        raise ValueError('请使用新的 .pdf 输出路径。覆盖原 PDF 需要 --overwrite。')
    base=args.base_pdf.resolve() if args.base_pdf else None
    if base and (not args.pages or not base.is_file() or base==out):
        raise ValueError('局部替换需要 --pages 和现有 --base-pdf，输出必须是另一份文件。')
    edits=read_edits(args.edits)
    expected=[]
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp, pdf.open() as doc:
        candidate=Path(tmp)/'checked.pdf'
        with sync_playwright() as pw:
            browser=open_browser(pw,args.browser,args.install_browser)
            try:
                tab=browser.new_page(viewport={'width':1920,'height':1080},reduced_motion='reduce',
                                     service_workers='block')
                tab.set_default_timeout(60000)
                tab.route('**/*',lambda r: r.abort() if urlsplit(r.request.url).scheme in ('http','https') else r.continue_())
                tab.emulate_media(media='screen')
                tab.goto(src.as_uri()+'?slide=1',wait_until='load')
                if edits:
                    tab.evaluate("""edits=>{const key=document.documentElement.dataset.reportKey||location.pathname;
                       localStorage.setItem(key+'-text-v2',JSON.stringify(edits))}""",edits)
                    tab.reload(wait_until='load')
                    keys=tab.locator('[data-edit-key]').evaluate_all('els=>els.map(e=>e.dataset.editKey)')
                    if set(edits)-set(keys):
                        raise ValueError('部分编辑字段与网页不符，请核对文案导出版本。')
                total=tab.locator('#deck > .slide').count()
                pages=selected(args.pages,total)
                tab.add_style_tag(content=STYLE)
                for n in pages:
                    try:
                        fields=tab.evaluate(PREPARE,n-1)
                        raw=tab.pdf(width='20in',height='11.25in',prefer_css_page_size=True,
                                    print_background=True,display_header_footer=False,page_ranges='1')
                        add_sheet(doc,raw,args.size)
                        expected.append((n,fields))
                    except Exception as exc:
                        raise RuntimeError(f'第 {n} 页导出失败：{str(exc)[:320]}') from exc
            finally:
                browser.close()
        if base:
            merge_updates(base,doc,pages,total,candidate)
        else:
            doc.save(candidate,garbage=4,deflate=True)
        count=verify(candidate,expected,args.size,total if base else None)
        if args.overwrite:
            os.replace(candidate,out)
        else:
            # Exclusive creation prevents a late overwrite.
            with candidate.open('rb') as inp, out.open('xb') as dest:
                shutil.copyfileobj(inp,dest)
    return dict(output=str(out),size=args.size,pages=total if base else len(expected),verifiedPages=len(expected),verifiedCharacters=count)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--site',type=Path,required=True,help='Saved site directory or standalone HTML')
    p.add_argument('--output','-o',type=Path,required=True)
    p.add_argument('--size',choices=['screen','a3'],default='screen')
    p.add_argument('--pages',help='One-based, e.g. 1,3-5')
    p.add_argument('--edits',type=Path,help='Exported text-editor JSON')
    p.add_argument('--base-pdf',type=Path,help='Replace selected pages in a new copy of an existing PDF')
    p.add_argument('--browser',type=Path)
    p.add_argument('--install-browser',action='store_true',help='Download Chromium only when no browser is available')
    p.add_argument('--overwrite',action='store_true')
    try:
        print(json.dumps(export(p.parse_args()),ensure_ascii=False))
    except ImportError as exc:
        sys.exit(f'缺少依赖 {exc.name}。请用技能中的 run.cmd 或 run.sh 启动。')
    except Exception as exc:
        sys.exit(str(exc)[:1300])


if __name__=='__main__':
    main()
