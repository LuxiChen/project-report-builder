"""Resolve a compatible Node runtime and run one bundled entry point."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
CACHE = Path.home()/'.project-report-builder'/'runtime'


def platform_id():
    system = {'win32':'win', 'darwin':'darwin', 'linux':'linux'}.get(sys.platform)
    cpu = {'amd64':'x64','x86_64':'x64','arm64':'arm64','aarch64':'arm64'}.get(platform.machine().lower())
    if not system or not cpu:
        raise ValueError('This platform needs an existing Node.js >= 20.')
    return f'{system}-{cpu}'


def pinned(app, target):
    for line in (ROOT/'runtimes.lock').read_text('ascii').splitlines():
        kind, tag, digest, url = line.split()
        if (kind,tag)==(app,target) and re.fullmatch('[0-9a-f]{64}',digest):
            return digest,url
    raise ValueError('No matching runtime for '+target)


def suitable(node):
    if not node:
        return False
    try:
        return sp.run([str(node),'-e','process.exit(parseInt(process.versions.node,10)>=20?0:1)'],
                      timeout=10,stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0
    except (OSError,sp.TimeoutExpired):
        return False


def fetch(url, digest, output):
    if not url.startswith('https://nodejs.org/dist/'):
        raise ValueError('Invalid Node source')
    request=urllib.request.Request(url,headers={'User-Agent':'project-report-builder'})
    with urllib.request.urlopen(request,timeout=90) as response, output.open('xb') as f:
        if not response.geturl().startswith('https://nodejs.org/'):
            raise ValueError('Unexpected Node download redirect')
        shutil.copyfileobj(response,f)
    with output.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
            raise ValueError('Node checksum mismatch. Download rejected.')


def unpack(pkg,url,folder):
    name=url.rsplit('/',1)[1]
    if name.endswith('.zip'):
        with zipfile.ZipFile(pkg) as z:
            prefix=name[:-4]+'/'
            for member in ('node.exe','LICENSE'):
                with z.open(prefix+member) as inp, (folder/member).open('xb') as out:
                    shutil.copyfileobj(inp,out)
    else:
        with tarfile.open(pkg,'r:gz') as z:
            prefix=name.removesuffix('.tar.gz')+'/'
            for member in ('bin/node','LICENSE'):
                info=z.getmember(prefix+member)
                if not info.isfile():
                    raise ValueError('Invalid Node archive')
                with z.extractfile(info) as inp, (folder/Path(member).name).open('xb') as out:
                    shutil.copyfileobj(inp,out)
        (folder/'node').chmod(0o755)


def ensure_node():
    current=shutil.which('node')
    if suitable(current):
        return Path(current)
    target=platform_id()
    digest,url=pinned('node',target)
    dest=CACHE/('node-'+digest[:12])
    exe='node.exe' if os.name=='nt' else 'node'
    if not suitable(dest/exe):
        print('Preparing private Node.js runtime for '+target+' ...',flush=True)
        CACHE.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            pkg=Path(tmp)/'node.pkg'
            folder=Path(tmp)/'ready'
            folder.mkdir()
            fetch(url,digest,pkg)
            unpack(pkg,url,folder)
            # Publish the verified file before execution. Windows may briefly
            # hold a lock on a newly executed binary even after process exit.
            for attempt in range(8):
                try:
                    if not (dest/exe).exists():
                        folder.rename(dest)
                    break
                except PermissionError:
                    if attempt==7:
                        raise
                    time.sleep(.5)
        for attempt in range(6):
            if suitable(dest/exe):
                break
            time.sleep(.5)
        else:
            raise ValueError('Node.js runtime could not start. Check platform and execution permissions: '+str(dest/exe))
    os.environ['PATH']=str(dest)+os.pathsep+os.environ.get('PATH','')
    return dest/exe


def requirements(task, args):
    # Keep dependency-free tools usable offline even on a fresh machine.
    if task in {'outline_sync', 'validate_outline', 'attach_table', 'apply_plan_patch',
                'create_project_copy', 'scan_project', 'project_model', 'agent_install', 'zip_install'}:
        return False, ()
    if task == 'validate_report':
        return '--skip-node' not in args, ()
    if task == 'report_pipeline':
        if args and args[0] == 'resolve':
            return False, ()
        node = bool(args and args[0] in ('build', 'full') and '--skip-node' not in args)
        return node, ('Pillow', 'PyMuPDF')
    if task in {'plan_pages', 'build_report', 'diagram_layers', 'diagram_motion'}:
        return False, ('Pillow', 'PyMuPDF')
    if task == 'package_report':
        return False, ('Pillow',)
    if task == 'export_editable_pdf':
        return False, ('playwright', 'PyMuPDF')
    if task == 'extract_tables':
        return False, ('openpyxl', 'pdfplumber')
    return True, None  # Full environment for tests and new entry points.


def main(args):
    if not args:
        raise ValueError('Usage: run.cmd manage.py check | run.cmd scripts/report_pipeline.py ...')
    task=(ROOT/args[0]).resolve()
    if not task.is_file() or task.suffix!='.py' or not (task==ROOT/'manage.py' or task.parent==ROOT/'scripts'):
        raise ValueError('Choose manage.py or a bundled scripts/*.py file.')
    if task==ROOT/'manage.py':
        return sp.call([sys.executable,'-B',str(task),*args[1:]])
    node, packages = requirements(task.stem, args[1:])
    if node:
        ensure_node()
    py = sys.executable
    if packages is None or packages:
        from manage import interpreter
        py = interpreter(install=True, packages=packages)
    return sp.call([py,'-B',str(task),*args[1:]])


if __name__=='__main__':
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (ValueError,OSError,sp.CalledProcessError) as error:
        raise SystemExit('Runtime setup failed: '+str(error))
