"""Install the public main archive without Git or credentials."""
from __future__ import annotations
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

REPO='LuxiChen/project-report-builder'
NAME=REPO.split('/')[1]
URL='https://codeload.github.com/'+REPO+'/zip/refs/heads/main'
MARK='.report-install.json'
MAX=16*1024*1024
LIMIT=256


def linked(p):
    return p.is_symlink() or bool(getattr(p.lstat(),'st_file_attributes',0)&0x400)


def fingerprint(root):
    files={}
    for p in root.rglob('*'):
        if linked(p):
            raise ValueError('安装目录含链接，停止自动更新。')
        if p.is_dir():
            continue
        if p==root/MARK or ('__pycache__' in p.relative_to(root).parts and p.suffix=='.pyc'):
            continue
        if not p.is_file() or p.stat().st_size>MAX or len(files)>=LIMIT:
            raise ValueError('安装目录含额外文件，已保留。')
        files[p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return files


def download():
    req=urllib.request.Request(URL,headers={'User-Agent':NAME,'Cache-Control':'no-cache'})
    with urllib.request.urlopen(req,timeout=18) as res:
        url=urllib.parse.urlparse(res.geturl())
        if (url.scheme,url.hostname)!=('https','codeload.github.com'):
            raise ValueError('不接受非 GitHub 的下载来源。')
        data=res.read(MAX+1)
    if len(data)>MAX:
        raise ValueError('下载超出大小限制。')
    return data


def unpack(data,dest):
    seen=set()
    size=0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist())>LIMIT:
            raise ValueError('ZIP 文件过多。')
        for info in z.infolist():
            name=info.filename.rstrip('/')
            parts=name.split('/')
            size+=info.file_size
            mode=stat.S_IFMT(info.external_attr>>16)
            if (info.orig_filename!=info.filename or parts[0]!=NAME+'-main' or '\\' in name or ':' in name or
                any(p in ('','.','..','.git',MARK) or p.endswith(('.', ' ')) for p in parts)
                or mode not in (0,stat.S_IFREG,stat.S_IFDIR) or name.casefold() in seen
                or size>MAX or len(parts)>10 or info.flag_bits&1):
                raise ValueError('ZIP 目录、类型或大小不符合要求。')
            seen.add(name.casefold())
            path=dest.joinpath(*parts[1:])
            if not path.resolve().is_relative_to(dest.resolve()) or any(re.fullmatch(r'(?i)(?:con|prn|aux|nul|(?:com|lpt)[0-9])(?:[.].*)?',v) for v in parts):
                raise ValueError('ZIP 路径异常。')
            if not info.is_dir():
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as out:
                    out.write(z.read(info))
        for required in ('SKILL.md','manage.py','scripts/zip_install.py','requirements.txt'):
            if not (dest/required).is_file():
                raise ValueError('缺少 '+required)
        if 'name: '+NAME not in (dest/'SKILL.md').read_text('utf8').splitlines()[:5]:
            raise ValueError('技能身份不符。')
        return z.comment.decode('ascii') if re.fullmatch(rb'[a-f0-9]{40}',z.comment) else hashlib.sha256(data).hexdigest()


def read_state(target):
    f=target/MARK
    if not f.is_file() or linked(f):
        raise ValueError('现有目录不是已登记的 ZIP 安装，请保留原目录并检查来源。')
    state=json.loads(f.read_text('utf8'))
    if state.get('repo')!=REPO or not state.get('files') or fingerprint(target)!=state['files']:
        raise ValueError('ZIP 安装有本地修改或来源不符，已停止覆盖。')
    return state


def replace_files(target,stage,old,new):
    # Individual file replacement also works when a Windows terminal is inside target.
    changed=[p for p in sorted(old.keys()|new.keys()) if old.get(p)!=new.get(p)]
    if __package__:
        from .doubao_install import support_home
    else:
        from doubao_install import support_home
    backup=support_home(target)/'skill-backups'/NAME
    backup.mkdir(parents=True,exist_ok=True)
    saved=Path(tempfile.mkdtemp(prefix='before-update-',dir=backup))
    shutil.copytree(target,saved,dirs_exist_ok=True,symlinks=True)
    if read_state(saved)['files']!=old or read_state(target)['files']!=old:
        raise ValueError('更新期间文件发生变化，已停止。')
    done=[]
    try:
        for name in changed+[MARK]:
            dest=target/name
            if name in new or name==MARK:
                dest.parent.mkdir(parents=True,exist_ok=True)
                os.replace(stage/name,dest)
            else:
                dest.unlink()
            done.append(name)
        read_state(target)
    except BaseException:
        for name in reversed(done):
            if name in old or name==MARK:
                shutil.copy2(saved/name,target/name)
            else:
                (target/name).unlink()
        raise
    print('上版备份',saved)


def install_zip(target,validate,update_only=False,*,archive=None):
    if os.path.lexists(target) and (linked(target) or not target.is_dir() or (target/'.git').exists()):
        raise ValueError('不能用 ZIP 覆盖链接、普通文件或 Git 仓库。')
    old=read_state(target) if target.exists() else None
    if update_only and not old:
        raise ValueError('尚未安装，不能仅更新。')
    if archive is not None:
        if old or update_only:
            raise ValueError('已有安装请使用 update，从远端检查最新版。')
        if not archive.is_file() or linked(archive) or archive.stat().st_size > MAX:
            raise ValueError('初装 ZIP 不可用。')
        with archive.open('rb') as stream:
            data=stream.read(MAX+1)
        if len(data)>MAX:
            raise ValueError('初装 ZIP 过大。')
    else:
        data=download()
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.report-zip-',dir=target.parent) as tmp:
        stage=Path(tmp)/NAME
        rev=unpack(data,stage)
        files=fingerprint(stage)
        if archive is not None and files!=fingerprint(Path(__file__).resolve().parents[1]):
            raise ValueError('初装 ZIP 与当前启动器目录不一致。请使用同一次下载的原始文件。')
        if old and old['files']==files:
            if not update_only:
                validate(target,target)
            print('ZIP 已是最新版本',rev[:12],target)
            return
        validate(stage,target)
        if fingerprint(stage)!=files:
            raise ValueError('测试期间文件发生变化。')
        (stage/MARK).write_text(json.dumps(dict(repo=REPO,version=rev,files=files),indent=2),encoding='utf8')
        if old:
            replace_files(target,stage,old['files'],files)
        elif not os.path.lexists(target):
            stage.rename(target)
        else:
            raise ValueError('目标目录已出现，未覆盖。')
    print('ZIP 已更新' if old else 'ZIP 已安装',rev[:12],target)


def automatic(target,perform):
    """One check per day, only for managed consumer installs, never the author's checkout."""
    if os.environ.get('REPORT_SKILL_NO_AUTO_UPDATE')=='1' or not target.is_dir() or linked(target):
        return
    marker=target/MARK if (target/MARK).is_file() else target/'.git'/'report-managed'
    if not marker.is_file() or linked(marker) or time.time()-marker.stat().st_mtime<86400:
        return
    try:
        os.utime(marker,None)
        perform()
    except Exception as exc:
        print('自动检查未完成，保留原版本。',str(exc)[:200])
