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
from runtime import ensure_node
import zipfile
from scripts.zip_install import automatic, install_zip, MARK
from scripts.doubao_install import support_home
from scripts.agent_install import NAME, AGENTS, ALIASES, select

ROOT = Path(__file__).resolve().parent
REPO = 'LuxiChen/' + NAME
URL = 'https://github.com/' + REPO + '.git'
# Keep optional Python dependencies next to the agent's skills folder.
ENV = (support_home(ROOT) if ROOT.parent.name in ('skills','.user_skills') else Path.home()/'.agents')/'skill-envs'/NAME
if os.environ.get('REPORT_SKILL_VALIDATION_HOME'):
    ENV=Path(os.environ['REPORT_SKILL_VALIDATION_HOME'])/'skill-envs'/NAME
VENV_PY = ENV/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
os.environ.update(PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
MODULES = {'Pillow': 'PIL.Image', 'PyMuPDF': 'pymupdf', 'openpyxl': 'openpyxl',
           'pdfplumber': 'pdfplumber', 'playwright': 'playwright.sync_api'}
IMPORTS = '''import importlib, sys, re
from importlib.metadata import version
if sys.version_info < (3,11): raise SystemExit(1)
for item in sys.argv[1:]:
    module,spec=item.split(':',1)
    importlib.import_module(module)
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


def available(py, packages=None):
    specs=[]
    for line in (ROOT/'requirements.txt').read_text('utf8').splitlines():
        name=line.split('>=')[0]
        if packages is None or name in packages:
            specs.append(MODULES[name]+':'+line)
    try:
        return Path(py).is_file() and sp.run([str(py),'-c',IMPORTS,*specs],
                stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0
    except OSError:
        return False


def interpreter(install=False, packages=None):
    for py in (VENV_PY, sys.executable):
        if available(py, packages):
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
        # full includes structural validation and the inline JavaScript syntax check.
    print('测试通过。')


def clean_checkout(path):
    check_repo(path)
    if git('status','--porcelain','--untracked-files=all',cwd=path):
        raise ValueError('本地有未提交修改，已停止更新。请先检查并同步或备份。')


def validate_copy(path, target):
    # Use the final environment for the preflight, never a venv inside the repo.
    env={**os.environ, 'REPORT_SKILL_VALIDATION_HOME':str(support_home(target))}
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
            if not update_only:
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
            (candidate/'.git'/'report-managed').touch()
            candidate.rename(target)
        status='已安装'
    print(status,git('rev-parse','--short','HEAD',cwd=target),target)


def verify_public():
    # Confirm public readability without requesting anyone's credentials.
    url='https://raw.githubusercontent.com/'+REPO+'/main/SKILL.md'
    with urllib.request.urlopen(url,timeout=15) as r:
        if 'name: '+NAME not in r.read(512).decode('utf8','ignore').splitlines():
            raise ValueError('公开仓库身份不符。')


def use_system_network():
    # Git for Windows does not automatically inherit the OS HTTPS proxy.
    # Respect Git and shell overrides. Never print or save proxy settings.
    if os.name!='nt' or not shutil.which('git') or any(os.environ.get(k) for k in ('HTTPS_PROXY','ALL_PROXY')):
        return
    if sp.run(['git','config','--get-urlmatch','http.proxy',URL],cwd=ROOT,
              stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0:
        return
    proxy=urllib.request.getproxies().get('https')
    if proxy and not urllib.request.proxy_bypass('github.com'):
        os.environ['HTTPS_PROXY']=proxy


def deploy(target,method,only,archive=None):
    if os.path.lexists(target) and (target/MARK).exists():
        if method=='git':
            raise ValueError('现有安装使用 ZIP，请沿用 ZIP 更新。')
        method='zip'
    if method=='auto' and not os.path.lexists(target) and shutil.which('git'):
        try:
            run('git','ls-remote','--exit-code',URL,'refs/heads/main',capture=True)
        except (OSError,sp.CalledProcessError):
            print('Git 连接失败，改用公开 ZIP。')
            method='zip'
    if method=='auto':
        method='git' if shutil.which('git') else 'zip'
    if method=='zip':
        install_zip(target,validate_copy,only,archive=archive)
    elif not shutil.which('git'):
        raise ValueError('请选择 ZIP 安装，或先安装 Git。')
    else:
        install(target,only)


def audit():
    allowed = re.compile(r'(?:SKILL\.md|README\.md|LICENSE|INSTALL\.md|CHANGELOG\.md|NOTICE\.md|requirements\.txt|manage\.py|runtime\.py|runtimes\.lock|run\.cmd|run\.sh|install\.cmd|sync\.cmd|install\.sh|\.gitignore|\.gitattributes|agents/openai\.yaml|references/[^/]+\.md|scripts/[\w-]+\.py|assets/汇报大纲-(?:example|template)\.md|assets/diagram-motion\.(?:css|js)|assets/reference-site/(?:index\.html|images/(?:court|walk)\.svg|assets/(?:report-layouts\.css|motion\.min\.js)|tools/[\w-]+\.mjs))')
    unsafe = re.compile(r'(?i)(?:[a-z]:[\\/](?:users|documents and settings)[\\/]|(?<![a-z0-9_.-])/(?:Users|home)/[\w .-]+/|github_pat_[\w]{20,}|gh[pousr]_[\w]{20,}|-----BEGIN [\w ]*PRIVATE KEY|(?:amap_key|securityJsCode|api[_-]?key|access[_-]?token)\s*[:=]\s*["\x27][a-z0-9_-]{12,}|data:image/[\w+.-]+;base64,[\w+/=]{256,})')
    files=git('ls-files','-co','--exclude-standard','-z').split('\0')
    for path in filter(None,files):
        f=ROOT/path
        if not allowed.fullmatch(path) or f.is_symlink() or not f.resolve().is_relative_to(ROOT):
            raise ValueError('文件不在分享范围，请人工检查 '+path)
        if f.is_file() and re.search(r'(?i)(?:\d{2,3}\.\d{4,}\s*,\s*\d{2}\.\d{4,}|[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)1[3456789]\d{9}(?!\d)|[\u4e00-\u9fff]{2,}(?:大道|有限公司|工程设计院))',f.read_text('utf-8-sig')):
            raise ValueError('请检查地址、坐标、联系信息或机构名 '+path)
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
    verify_public()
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
    p.add_argument('--archive',type=Path,help='Reuse the fresh GitHub ZIP from this installation')
    p.add_argument('--method',choices=['auto','git','zip'],default='auto')
    p.add_argument('action',choices=['auto-update','install','update','detect','setup','check','audit','sync'])
    p.add_argument('--agent', choices=('auto',*AGENTS,*ALIASES), default='auto')
    p.add_argument('--doubao-dir',type=Path,help='Confirmed existing user skills folder for one Doubao profile')
    p.add_argument('--dry-run',action='store_true',help='Resolve only, without writes or network access')
    p.add_argument('-m',default='更新建筑汇报 Skill')
    a=p.parse_args()
    if a.doubao_dir is not None and a.action not in ('detect','install','update'):
        p.error('--doubao-dir is only for detect, install or update')
    if a.archive and (a.action!='install' or a.method!='zip'):
        p.error('--archive requires install --method zip')
    if a.action in ('detect','install','update','auto-update'):
        agent,target,reason=select(a.agent,ROOT,a.action not in ('detect','auto-update') and not a.dry_run,a.doubao_dir)
        print(json.dumps(dict(agent=agent,target=str(target),detectedBy=reason,installed=(target/'SKILL.md').is_file()),ensure_ascii=False),flush=True)
        if a.action=='detect' or a.dry_run:
            return
    elif a.dry_run or a.agent!='auto' or a.method!='auto':
        p.error('--agent 和 --dry-run 仅用于 detect、install 或 update')
    if a.action in ('sync','audit') and not shutil.which('git'):
        raise ValueError('维护仓库需要 Git。')
    if sys.version_info<(3,11):
        raise ValueError('请通过 install.cmd 或 sh install.sh 安装便携 Python。')
    if a.action in ('setup','check','sync'):
        print('Node.js',ensure_node(),flush=True)
    if a.action=='sync' or (a.action in ('install','update','auto-update') and a.method!='zip' and not (target/MARK).exists()):
        use_system_network()
    if a.action=='auto-update':automatic(target,lambda:deploy(target,a.method,True))
    elif a.action in ('install','update'):deploy(target,a.method,a.action=='update',a.archive)
    elif a.action=='sync':sync(a.m)
    elif a.action=='audit':audit()
    else:check(a.action=='setup')


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,sp.CalledProcessError,zipfile.BadZipFile) as e:
        sys.exit('操作中止。'+str(e))
