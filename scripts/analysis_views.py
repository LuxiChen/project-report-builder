"""Opt-in views of approved architectural drawings, with no inferred geometry."""
import re
from report_components import esc
from report_templates import section, heading, paragraphs, img

from diagram_motion import MODES
VIEWS = ('意见索引','滑动比选',*sorted(MODES))

def bind_views(pages):
    ids = {p['id']:i for i,p in enumerate(pages)}
    for page in pages:
        settings=page.get('settings',{})
        mode=settings.get('版式')
        if mode not in VIEWS:
            continue
        if mode=='意见索引':
            targets=re.split('[，, ]+',settings.get('意见目标','').strip())
            lines=[x.strip() for x in page.get('body','').splitlines() if x.strip()]
            if len(lines)!=len(targets) or any(k not in ids for k in targets):
                raise ValueError('请逐条提供意见正文及对应页面标识')
            page['reviewLinks']=[[x,k,ids[k]] for x,k in zip(lines,targets)]
            continue
        if page.get('diagram') or page.get('diagramIssue'):
            continue
        images=page['images']
        labels=[i.get('alt','') for i in images]
        if len(images)<2 or (mode=='滑动比选' and len(images)!=2) or '' in labels or len(set(labels))!=len(labels):
            raise ValueError('请提供已对齐的图件和各自唯一的状态名称')
        if any(i.get('exists') is False or re.search(r'\.(pdf|ai)$',i.get('target',''),re.I) for i in images):
            raise ValueError('请先核实源图并输出同坐标系的网页用图')

def render(page, number, total, copier):
    if page.get('diagram'):
        from diagram_motion import render as diagram
        return diagram(page,number,total,copier)
    mode=page['settings']['版式']
    body=heading(page,'REVIEW' if mode=='意见索引' else 'DESIGN ANALYSIS')
    if mode=='意见索引':
        links=''.join(f'<button type="button" class="toc-sub-link" data-review-target="{esc(k)}" data-toc-target="{n}"><b>{i:02}</b> {esc(t)}</button>' for i,(t,k,n) in enumerate(page['reviewLinks'],1))
        return section(page,number,total,body+'<div class="report-review-list">'+links+'</div>',label='REVIEW')
    pics=page['images']
    frames=''.join(img(x,copier,f'data-view-index="{i}"') for i,x in enumerate(pics))
    if mode=='滑动比选':
        controls=f'<label>{esc(pics[0]["alt"])} <input type="range" min="0" max="100" value="50" aria-label="左右对比位置"> {esc(pics[1]["alt"])}</label>'
    else:
        controls=''.join(f'<button type="button" aria-pressed="{str(i==0).lower()}" data-view-select="{i}">{esc(x["alt"])}</button>' for i,x in enumerate(pics))
    body+=f'''<div class="report-analysis-layout" data-anim="up"><div class="report-states" data-view="{mode}">
    <div class="report-state-art">{frames}</div><div class="report-state-controls">{controls}</div></div>
    <aside class="analysis-note"><div class="note-index">KEY FINDING</div><h3>{esc(page.get('conclusion') or page['title'])}</h3>{paragraphs(page.get('body',''),'detail')}</aside></div>'''
    return section(page,number,total,body,label='DESIGN ANALYSIS')

STYLE = """<style>
#deck .report-review-list {display:grid;gap:1em;max-height:64vh;overflow:auto;align-content:start;margin-top:3vh}
#deck .report-review-list button {display:flex;align-items:center;gap:1.2em;color:inherit;font:inherit;font-size:clamp(16px,1.8vw,36px);text-align:left;white-space:normal;line-height:1.4;border:0;border-top:1px solid #bbb;background:transparent;padding:.7em;cursor:pointer}
.report-review-list b {color:#002fa7}
.report-states {display:grid;grid-template-rows:minmax(0,1fr) auto;min-height:0;height:100%;min-width:0}
.report-state-art {position:relative;min-height:0}
.report-state-art img {position:absolute;inset:0;width:100%;height:100%;object-fit:contain;pointer-events:none}
.report-states:not([data-view="滑动比选"]) img:not(:first-child):not(.chosen),.report-state-art:has(.chosen) img:not(.chosen) {visibility:hidden}
.report-states[data-view="滑动比选"] img:last-child {clip-path:inset(0 0 0 var(--cut,50%))}
.report-state-controls {display:flex;justify-content:center;align-items:center;gap:.4em;flex-wrap:wrap;font-size:clamp(13px,1.1vw,23px);padding:.45em 0}
.report-state-controls button {border:1px solid #002fa7;color:#002fa7;background:white;padding:.4em .8em;font:inherit;cursor:pointer}
.report-state-controls button[aria-pressed=true] {background:#002fa7;color:white}
.report-state-controls input {width:min(22vw,230px);vertical-align:middle;accent-color:#002fa7;touch-action:none}
@media screen and (max-height:540px) and (orientation:landscape){.report-states{height:calc(100% - 50px);align-self:start}.report-review-list{max-height:50vh!important}}
@media print {.report-state-controls{display:none}.report-states[data-view="分层分析"] .report-state-art img:not(:last-child){display:none}.report-states[data-view="分层分析"] .report-state-art img:last-child{visibility:visible!important}}
</style>"""

SCRIPT = """<script>
document.querySelectorAll('#deck .report-states').forEach(box=>{
 const controls=box.querySelector('.report-state-controls');
 for(const type of ['pointerdown','touchstart','keydown','click'])controls.addEventListener(type,e=>e.stopPropagation());
 controls.addEventListener('input',e=>box.style.setProperty('--cut',e.target.value+'%'));
 const choose=button=>{
   controls.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(button===b)));
   box.querySelectorAll('img').forEach(im=>im.classList.toggle('chosen',im.dataset.viewIndex===button.dataset.viewSelect));
 };
 controls.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>choose(b)));
});
</script>"""


