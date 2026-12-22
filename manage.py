"""Install, validate or synchronize the local skill without touching project directories."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import urllib.request
import venv
from scripts.agent_install import NAME, AGENTS, ALIASES, select

ROOT = Path(__file__).resolve().parent
REPO = 'LuxiChen/' + NAME
URL = 'https://github.com/' + REPO + '.git'
# Keep optional Python dependencies next to the agent's skills folder.
ENV = (ROOT.parent.parent if ROOT.parent.name=='skills' else Path.home()/'.agents')/'skill-envs'/NAME
if os.environ.get('REPORT_SKILL_VALIDATION_HOME'):
    ENV=Path(os.environ['REPORT_SKILL_VALIDATION_HOME'])/'skill-envs'/NAME
VENV_PY = ENV/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
os.environ.update(PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
IMPORTS = '''from PIL import Image
import pymupdf, openpyxl, pdfplumber, sys, re
from importlib.metadata import version
if sys.version_info < (3,11): raise SystemExit(1)
for spec in sys.argv[1:]:
    name, required=spec.split('>=')
    minimum=tuple(map(int,required.split('.')))
    current=tuple(map(int,re.match(r'[0-9.]+',version(name))[0].rstrip('.').split('.')))
    if current < minimum: raise SystemExit(1)
'''


def run(*args, cwd=ROOT, capture=False):
    cmd = [str(x) for x in args]
    result = sp.run(cmd, cwd=cwd, check=True, stdout=sp.PIPE if capture else None,
                    encoding='utf8', errors='replace')
    return result.stdout.rstrip('\n') if capture else ''


def git(*args, cwd=ROOT):
    return run('git', *args, cwd=cwd, capture=True)


def check_repo(path):
    if not (path/'.git').is_dir() or path.resolve()!=Path(git('rev-parse','--show-toplevel',cwd=path)).resolve():
        raise ValueError('目标目录不是独立的 Git 仓库，已保留原文件。')
    for args in [('remote','get-url','--all','origin'), ('remote','get-url','--push','--all','origin')]:
        if git(*args,cwd=path) != URL:
            raise ValueError('远程仓库地址不符，停止操作。')
    if git('branch','--show-current',cwd=path)!='main':
        raise ValueError('请先检查当前分支，自动操作仅支持 main。')


def available(py):
    specs=(ROOT/'requirements.txt').read_text('utf8').splitlines()
    try:
        return Path(py).is_file() and sp.run([str(py),'-c',IMPORTS,*specs],
                stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0
    except OSError:
        return False


def interpreter(install=False):
    for py in (VENV_PY, sys.executable):
        if available(py):
            return str(py)
    if not install:
        raise ValueError('请先运行安装程序，补齐 Python 依赖。')
    venv.EnvBuilder(with_pip=True).create(ENV)
    run(VENV_PY,'-m','pip','install','-r',ROOT/'requirements.txt')
    if not available(VENV_PY):
        raise ValueError('依赖检查未通过。')
    return str(VENV_PY)


def check(install=False):
    py = interpreter(install)
    print('Python',py,flush=True)
    run(py,'-m','unittest','discover','-s','scripts')
    with tempfile.TemporaryDirectory(prefix='report-skill-') as d:
        run(py,'scripts/report_pipeline.py','full','--outline','assets/汇报大纲-example.md',
            '--workspace',Path(d)/'plan','--output',Path(d)/'site')
        run('node','--experimental-vm-modules','tools/check_inline_scripts.mjs',cwd=Path(d)/'site')
    print('测试通过。')


def clean_checkout(path):
    check_repo(path)
    if git('status','--porcelain','--untracked-files=all',cwd=path):
        raise ValueError('本地有未提交修改，已停止更新。请先检查并同步或备份。')


def validate_copy(path, target):
    # Use the final environment for the preflight, never a venv inside the repo.
    env={**os.environ, 'REPORT_SKILL_VALIDATION_HOME':str(target.parent.parent)}
    sp.run([sys.executable,'-B',str(path/'manage.py'),'setup'],cwd=path,env=env,check=True)


def install(target,update_only=False):
    print('目标目录',target,flush=True)
    if target.is_symlink() or (hasattr(target,'is_junction') and target.is_junction()):
        raise ValueError('目标是链接。请更新源目录，未改动链接。')
    if os.path.lexists(target):
        clean_checkout(target)
        run('git','fetch','origin','main',cwd=target)
        before=git('rev-parse','HEAD',cwd=target)
        revision=git('rev-parse','FETCH_HEAD',cwd=target)
        if before!=revision:
            if sp.run(['git','merge-base','--is-ancestor',before,revision],cwd=target).returncode:
                raise ValueError('本地有尚未推送的提交或分支已分叉，停止更新。')
            with tempfile.TemporaryDirectory(prefix='skill-test-') as d:
                candidate=Path(d)/NAME
                run('git','clone','--quiet','--no-checkout','--local','--no-hardlinks',target,candidate)
                run('git','checkout','--quiet','--detach',revision,cwd=candidate)
                validate_copy(candidate,target)
            clean_checkout(target)
            if git('rev-parse','HEAD',cwd=target)!=before:
                raise ValueError('测试期间版本发生变化，请重新检查。')
            run('git','merge','--no-overwrite-ignore','--ff-only',revision,cwd=target)
            status='已更新'
        else:
            validate_copy(target,target)
            status='已是最新版本'
    else:
        if update_only:
            raise ValueError('未找到对应安装。请确认 Agent 或先执行 install。')
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.report-setup-',dir=target.parent) as d:
            candidate=Path(d)/NAME
            run('git','clone','--branch','main','--single-branch',URL,candidate)
            check_repo(candidate)
            validate_copy(candidate,target)
            if os.path.lexists(target):
                raise ValueError('安装期间目标目录已出现。保留原文件。')
            candidate.rename(target)
        status='已安装'
    print(status,git('rev-parse','--short','HEAD',cwd=target),target)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def verify_private():
    # Use Git's own HTTPS helper only for the owner's GitHub session. No token on disk or command line.
    request='protocol=https\nhost=github.com\nusername=LuxiChen\n\n'
    result=sp.run(['git','credential','fill'],cwd=ROOT,input=request,text=True,capture_output=True,
                  env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GCM_INTERACTIVE':'never'})
    password=dict(s.split('=',1) for s in result.stdout.splitlines() if '=' in s).get('password')
    if result.returncode or not password:
        raise ValueError('请先使用 Git 登录仓库所有者账号。')
    req=urllib.request.Request('https://api.github.com/repos/'+REPO,
            headers={'Authorization':'Bearer '+password,'User-Agent':NAME})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as response:
        info=json.load(response)
    if info.get('private') is not True or info.get('full_name')!=REPO:
        raise ValueError('无法确认目标为预期的私有仓库，已停止推送。')


def audit():
    allowed = re.compile(r'(?:SKILL\.md|README\.md|INSTALL\.md|CHANGELOG\.md|NOTICE\.md|requirements\.txt|manage\.py|install\.cmd|sync\.cmd|install\.sh|\.gitignore|\.gitattributes|agents/openai\.yaml|references/[^/]+\.md|scripts/[\w-]+\.py|assets/汇报大纲-(?:example|template)\.md|assets/diagram-motion\.(?:css|js)|assets/reference-site/(?:index\.html|images/(?:court|walk)\.svg|assets/(?:report-layouts\.css|motion\.min\.js)|tools/[\w-]+\.mjs))')
    unsafe = re.compile(r'(?i)(?:[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:Users|home)/[\w .-]+/|github_pat_[\w]{20,}|gh[pousr]_[\w]{20,}|-----BEGIN [\w ]*PRIVATE KEY|(?:amap_key|securityJsCode|api[_-]?key|access[_-]?token)\s*[:=]\s*["\x27][a-z0-9_-]{12,}|data:image/[\w+.-]+;base64,[\w+/=]{256,})')
    files=git('ls-files','-co','--exclude-standard','-z').split('\0')
    for path in filter(None,files):
        f=ROOT/path
        if not allowed.fullmatch(path) or f.is_symlink() or not f.resolve().is_relative_to(ROOT):
            raise ValueError('文件不在分享范围，请人工检查 '+path)
        if f.exists() and (f.stat().st_size>2_000_000 or unsafe.search(f.read_text('utf-8-sig'))):
            raise ValueError('请检查文件内容 '+path)
    print('分享范围检查通过。')
    return list(dict.fromkeys(filter(None,files)))


def sync(message):
    check_repo(ROOT)
    if git('diff','--cached','--name-only'):
        raise ValueError('已存在手工暂存内容，先完成该次提交。')
    audit()
    check()
    verify_private()
    run('git','fetch','origin','main')
    run('git','merge-base','--is-ancestor','FETCH_HEAD','HEAD')
    if git('status','--porcelain'):
        files=audit()
        run('git','add','--all','--',*files)
        run('git','diff','--cached','--stat')
        run('git','commit','-m',message)
    run('git','push','origin','HEAD:refs/heads/main')
    print('已同步到',URL)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['install','update','detect','setup','check','audit','sync'])
    p.add_argument('--agent', choices=('auto',*AGENTS,*ALIASES), default='auto')
    p.add_argument('--dry-run',action='store_true',help='Resolve only, without writes or network access')
    p.add_argument('-m',default='更新建筑汇报 Skill')
    a=p.parse_args()
    if a.action in ('detect','install','update'):
        agent,target,reason=select(a.agent,ROOT,a.action!='detect' and not a.dry_run)
        print(json.dumps(dict(agent=agent,target=str(target),detectedBy=reason,installed=(target/'SKILL.md').is_file()),ensure_ascii=False),flush=True)
        if a.action=='detect' or a.dry_run:
            return
    elif a.dry_run or a.agent!='auto':
        p.error('--agent 和 --dry-run 仅用于 detect、install 或 update')
    if sys.version_info<(3,11) or not shutil.which('git') or not shutil.which('node'):
        raise ValueError('请先安装 Python 3.11 或以上、Git 和 Node.js。')
    if int(run('node','-p','process.versions.node.split(".")[0]',capture=True))<20:
        raise ValueError('请先安装 Node.js 20 或更高版本。')
    if a.action in ('install','update'):install(target,a.action=='update')
    elif a.action=='sync':sync(a.m)
    elif a.action=='audit':audit()
    else:check(a.action=='setup')


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,sp.CalledProcessError) as e:
        sys.exit('操作中止。'+str(e))

