"""Inspect a report and propose reference changes. Never write to the site or overwrite an outline."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import os
import tempfile
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
from html.parser import HTMLParser
from collections import Counter

MARK = re.compile(r'<!-- report-sync-v1\n(.*?)\n-->', re.S)
COMMENT = re.compile(r'<!--.*?-->', re.S)
PAGE = re.compile(r'第[ \t]*(\d+)(?:[ \t]*[–—~～至\-][ \t]*(\d+))?[ \t]*页')
TOTAL = re.compile(r'(?m)^>[^\n]*?(?:共|对应|总页数[：:])[ \t]*(\d+)[ \t]*页')
DEPEND = re.compile(r'<!-- report-dependency (.*?) -->')
FACT = re.compile(r'<!-- report-fact (.*?) -->')

def read(path):
    return path.read_text(encoding='utf-8-sig')

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()

class MediaCache:
    """Optional acceleration for previews. Never used to sign off a revision."""
    def __init__(self, directory, site):
        directory = directory.resolve()
        if directory.is_relative_to(site.resolve()):
            raise ValueError('Keep the preview cache outside the report directory.')
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / ('outline-media-' + digest(str(site.resolve()))[:20] + '.json')
        self.previous = {}
        self.current = {}
        if self.path.exists():
            data = json.loads(read(self.path))
            if not isinstance(data, dict) or data.get('format') != 'report-preview-1' or not isinstance(data.get('files'), dict):
                raise ValueError('Invalid preview cache. Omit --cache-dir for a complete rescan.')
            self.previous = data['files']

    @staticmethod
    def stamp(path):
        st = path.stat()
        return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

    def __call__(self, path):
        key = digest(str(path.resolve()))
        stamp = self.stamp(path)
        entry = self.current.get(key, self.previous.get(key))
        if not (isinstance(entry, list) and len(entry) == 2 and entry[0] == stamp
                and isinstance(entry[1], str) and re.fullmatch('[a-f0-9]{64}', entry[1])):
            entry = [stamp, file_hash(path)]
            if self.stamp(path) != stamp:
                raise ValueError('Source changed during preview. Retry the inspection.')
        self.current[key] = entry
        return entry[1]

    def save(self):
        if self.previous == self.current:
            return
        data = json.dumps({'format': 'report-preview-1', 'files': self.current})
        with tempfile.TemporaryDirectory(dir=self.path.parent) as tmp:
            part = Path(tmp) / 'preview.json'
            part.write_text(data, encoding='utf8')
            os.replace(part, self.path)


class Pages(HTMLParser):
    """Only index live sections, excluding the layout library and runtime."""
    def __init__(self):
        super().__init__()
        self.depth = self.section = 0
        self.pages = []
        self.current = None
        self.clips = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'template' and a.get('data-bridge'):
            self.clips.append([a['data-bridge'], a.get('data-src','')])
        if tag == 'div' and (self.depth or a.get('id') == 'deck'):
            self.depth += 1
        if not self.depth:
            return
        if tag == 'section':
            if self.current:
                self.section += 1
            elif 'slide' in (a.get('class') or '').split():
                self.section = 1
                self.current = dict(id=a.get('data-page-id',''), title=a.get('aria-label',''),
                                    layout=a.get('data-layout',''), assets=[], edits=[], text=[], tags=[])
                self.pages.append(self.current)
        if self.current:
            self.current['tags'].append(self.get_starttag_text())
            if a.get('data-edit-id'):
                self.current['edits'].append(a['data-edit-id'])
            for key in ('src','href','xlink:href','poster','data-src','data-full-src','data-detail-src'):
                value = a.get(key,'') or ''
                if value and (key not in ('href','xlink:href') or tag in ('image','use')) and not value.startswith(('#','data:')):
                    self.current['assets'].append(value)

    def handle_data(self, data):
        if self.current:
            self.current['text'].append(data)

    def handle_endtag(self, tag):
        if tag == 'div' and self.depth:
            self.depth -= 1
        if tag == 'section' and self.current:
            self.section -= 1
            if not self.section:
                self.current = None

def inventory(site, source=None, *, hash_media=file_hash):
    text = read(site/'index.html') if source is None else source
    parser = Pages()
    parser.feed(text)
    if not parser.pages:
        raise ValueError('No active #deck slides found')
    m = re.search(r'<(?:script|template)\b[^>]*\bid=["\x27]report-saved-text["\x27][^>]*>(.*?)</(?:script|template)>', text, re.S)
    saved = json.loads(m[1]).get('content',{}) if m and m[1].strip() else {}
    hashes = {}
    for p in parser.pages:
        for ref in p['assets']:
            if ref not in hashes and not urlsplit(ref).scheme and not ref.startswith('//'):
                f = (site/unquote(urlsplit(ref).path)).resolve()
                hashes[ref] = hash_media(f) if f.is_relative_to(site.resolve()) and f.is_file() else None
        fields = {k:saved[k] for k in p['edits'] if k in saved}
        p['hash'] = digest(json.dumps([p['tags'],p['text'],fields,[hashes.get(r) for r in p['assets']]],sort_keys=True))[:20]
        p['visible'] = ' '.join(' '.join(p['text']).split())
    return parser.pages, parser.clips, saved, hashes

def drift(site, pages, saved):
    """Compare with the previous generated baseline, never with proposed edits."""
    result = []
    plan = site/'report-plan.json'
    state = site/'build-state.json'
    ids = [p['id'] for p in pages]
    if not plan.is_file():
        result.append('No managed plan')
    else:
        data = json.loads(read(plan))
        managed = [p['id'] for p in data['pages']]
        if managed != ids:
            result.append(dict(planPages=len(managed),livePages=len(ids),
                               liveOnly=[x for x in ids if x not in managed],
                               planOnly=[x for x in managed if x not in ids],orderMismatch=True))
        paths = {x['resolved'] for p in data['pages'] for x in p.get('images',[]) if x.get('resolved') and not x.get('remote')}
        missing = sorted(x for x in paths if not Path(x).is_file())
        if missing:
            result.append(dict(missingPlanImages=len(missing),examples=missing[:2]))
    st = json.loads(read(state)) if state.is_file() else {}
    if st.get('pages') != len(ids):
        result.append(dict(buildPages=st.get('pages'),livePages=len(ids)))
    if not st.get('indexHash') or st['indexHash'] != file_hash(site/'index.html'):
        result.append('No verified build baseline or local changes to HTML')
    if saved:
        result.append(dict(savedTextFields=len(saved)))
    return result

def active(text):
    # Preserve offsets, including newlines, so edits affect labels but never paths/code.
    def hide(m):
        return ''.join('\n' if ch=='\n' else '\uFFFC' for ch in m[0])
    text = COMMENT.sub(hide,text)
    text = re.sub(r'(?ms)^[ \t]{0,3}(?P<fence>' + chr(96) + r'{3,}|~{3,})[^\n]*\n.*?^(?P=fence)[ \t]*$',hide,text)
    text = re.sub(r'(' + chr(96) + r'+)[^\n]*?\1',hide,text)
    text = re.sub(r'(?<=\])\((?:[^()\n]|\([^()\n]*\))*\)',hide,text)
    text = re.sub(r'(?im)^[ \t]*\[[^\]\n]+\]:[^\n]+|(?:https?://|[a-z]:[\\/])\S+|<[^>\n]+>',hide,text)
    return text

def refs(text):
    visible = active(text)
    results = []
    for kind,pattern in [('total',TOTAL),('page',PAGE)]:
        for m in pattern.finditer(visible):
            for g,num in enumerate(m.groups(),1):
                if num:
                    results.append((m.start(g),m.end(g),int(num),kind,visible.count('\n',0,m.start(g))+1))
    return sorted(results)

def audit(site, outline, raw, mode, asset=None, *, full=True, cache_dir=None):
    preview = mode in ('inspect', 'propose') and cache_dir is not None
    hash_media = MediaCache(cache_dir, site) if preview else file_hash
    pages, clips, saved, hashes = inventory(site, hash_media=hash_media)
    ids = [p['id'] for p in pages]
    positions = {k:i for i,k in enumerate(ids,1)}
    if '' in ids or len(set(ids))!=len(ids):
        raise ValueError('Missing or duplicate page IDs. Match manually before recording a baseline.')
    matches = MARK.findall(raw)
    if len(matches)>1 or ('<!-- report-sync-v1' in raw and not matches):
        raise ValueError('Invalid report-sync-v1 marker')
    old = json.loads(matches[0]) if matches else {}
    body = MARK.sub('',raw).rstrip()+'\n'
    body_hash = digest(body)
    then = old.get('pages',[])
    prior = {row[0]:row for row in then}
    new = [[p['id'],p['title'],p['hash']] for p in pages]
    issues, changes, alerts = [], [], []
    baseline = drift(site,pages,saved)
    results = dict(pages=len(ids),rebuildRisks=baseline,errors=issues,review=alerts,
                   added=[k for k in ids if k not in prior] if old else [],
                   removed=[k for k in prior if k not in positions],
                   moved=[k for i,k in enumerate(ids) if k in prior and then[i][0] != k] if len(then)==len(ids) else
                         [x[0] for i,x in enumerate(then,1) if x[0] in positions and positions[x[0]]!=i],
                   modified=[r[0] for r in new if r[0] in prior and prior[r[0]]!=r],
                   references=changes)
    if old and mode=='inspect' and old.get('body')!=body_hash:
        alerts.append('Working outline edited since last review. Compare drafts before merging.')
    if not old and mode!='record':
        issues.append('No baseline. Review page inventory and references before record.')
    if any(v is None for v in hashes.values()):
        issues.extend('Missing media: '+r for r,v in hashes.items() if v is None)
    if any(x[0] for x in clips):
        for key,ref in clips:
            if not ref or (not urlsplit(ref).scheme and not (site/unquote(urlsplit(ref).path)).is_file()):
                issues.append('Missing linked media: '+key)
    if mode=='check' and old and (then!=new or old.get('body')!=body_hash or old.get('media')!=clips):
        issues.append('Deck, media or outline changed since review. Review differences before recording again.')
    if mode=='propose' and old and old.get('body') != body_hash:
        issues.append('Use the previously reviewed outline for automatic reference migration. Merge subsequent edits separately.')
    if mode=='inspect' and full:
        results['inventory']=[dict(number=i,id=p['id'],title=p['title'],assets=p['assets']) for i,p in enumerate(pages,1)]
    if asset:
        results['uses']=[i for i,p in enumerate(pages,1) if any(asset in r for r in p['assets'])]
    sources={}
    for entry in DEPEND.findall(body):
        rule=json.loads(entry)
        source=rule['source']
        targets=rule['pages']
        if not (outline.parent/source).is_file():
            issues.append('Missing dependency: '+source)
        else:
            sources[source]=hash_media(outline.parent/source)
        if asset and asset in source:
            results['uses']=sorted(set(results['uses'])|{positions[k] for k in targets if k in positions})
        for key in targets:
            if key not in positions:
                issues.append('Removed dependent page: '+key)
    results['changedSources']=[f for f in sources if old and old.get('sources',{}).get(f)!=sources[f]]
    if mode=='check' and results['changedSources']:
        issues.append('Source files changed. Recheck all derived uses before recording.')
    facts={}
    for entry in FACT.findall(body):
        rule=json.loads(entry)
        key=rule['page']
        if key not in positions:
            issues.append('Missing data page: '+key)
            continue
        page=pages[positions[key]-1]
        if rule['evidence'] not in page['visible']:
            issues.append('Recheck evidence: '+rule['name']+' '+key)
        facts.setdefault(rule['name'],{})[key]=rule['value']
    for name,values in facts.items():
        if len(set(values.values()))>1:
            alerts.append(dict(metric=name,values=values))
    edits=[]
    tokens=refs(body)
    shorthand=[n for n,line in enumerate(active(body).splitlines(),1)
               if re.search(r'(?<![A-Za-z0-9])(?:[pP]\.?\s*\d{1,4}|第\s*\d+\s*[、，,]\s*\d+)(?![A-Za-z0-9])',line)]
    if shorthand:
        alerts.append(dict(manuallyCheckAbbreviatedReferences=shorthand))
    results['checkedReferences']=len(tokens)
    for start,end,num,kind,line in tokens:
        if kind=='total':
            goal=len(ids)
        elif mode in ('inspect','propose') and old and old.get('body')==body_hash:
            if not 1<=num<=len(then) or then[num-1][0] not in positions:
                issues.append(f'Line {line}: page {num} deleted or unknown. Resolve reference manually.')
                continue
            goal=positions[then[num-1][0]]
        else:
            goal=num
        if not 1<=goal<=len(ids):
            issues.append(f'Line {line}: page {num} out of range')
        elif num!=goal:
            changes.append(dict(line=line,old=num,new=goal))
            edits.append((start,end,str(goal)))
            if mode in ('record','check'):
                issues.append(f'Line {line}: expected {goal} instead of {num}')
    for m in PAGE.finditer(active(body)):
        if not m[2]:
            continue
        a,b=map(int,m.groups())
        if mode=='propose' and old and 1<=a<=b<=len(then):
            span=[positions.get(x[0]) for x in then[a-1:b]]
            if None in span or span!=list(range(span[0],span[0]+len(span))):
                issues.append(f'Review changed page range {a}–{b}')
        elif a>b:
            issues.append(f'Invalid page range {a}–{b}')
    if mode=='propose':
        for a,b,repl in reversed(edits):
            body=body[:a]+repl+body[b:]
        if matches:
            body+='\n<!-- report-sync-v1\n'+matches[0]+'\n-->\n'
    if mode=='record' and old and old.get('body')==body_hash and list(prior)!=ids and tokens:
        probe,_=audit(site,outline,raw,'propose')
        if probe['errors'] or probe['references']:
            issues.append('Unchanged outline still contains old references. Resolve proposal before recording.')
    if mode=='record':
        # Add a compact non-rendered index. No absolute paths or saved text are copied.
        baseline=dict(body=body_hash,pages=new,media=clips,sources=sources)
        data=json.dumps(baseline,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e')
        body+='\n<!-- report-sync-v1\n'+data+'\n-->\n'
    if preview:
        hash_media.save()
        results['previewCache'] = True
    return results,body

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=['inspect','propose','record','check'])
    ap.add_argument('--site',type=Path,required=True)
    ap.add_argument('--outline',type=Path,required=True,help='Canonical path used for asset resolution')
    ap.add_argument('--draft',type=Path,help='Read an isolated candidate instead of the canonical file')
    ap.add_argument('--out',type=Path,help='New, non-existing Markdown file outside the site')
    ap.add_argument('--full',action='store_true',help='Include the complete inspect inventory')
    ap.add_argument('--cache-dir',type=Path,help='Reuse media hashes for inspect/propose only')
    ap.add_argument('--asset',help='Find direct and declared derived uses by path or filename')
    ap.add_argument('--reviewed',action='store_true',help='Confirmed titles, assets, numbers and text against live report')
    args=ap.parse_args()
    if args.mode=='record' and not args.reviewed:
        ap.error('First review page bindings and edit the draft. Then pass --reviewed.')
    site=args.site.resolve()
    outline=args.outline.resolve()
    if args.mode in ('propose','record'):
        if not args.out or args.out.resolve().is_relative_to(site) or args.out.resolve()==outline or args.out.suffix.lower()!='.md':
            ap.error('Use --out with a fresh .md path outside the site and different from the canonical outline')
    results,body=audit(site,outline,read(args.draft or outline),args.mode,args.asset,
                       full=args.full,cache_dir=args.cache_dir)
    if args.mode in ('propose','record') and not results['errors']:
        with args.out.open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(body)
    print(json.dumps(results,ensure_ascii=False,indent=2))
    return int(bool(results['errors']))

if __name__=='__main__':
    sys.exit(main())
