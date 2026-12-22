"""Resolve one user-level skills directory without mutating the filesystem."""
from __future__ import annotations

import os
import sys
from pathlib import Path

if __package__:
    from . import doubao_install
else:
    import doubao_install

NAME = 'project-report-builder'
AGENTS = ('codex', 'claude-code', 'cursor', 'gemini-cli', 'openclaw', 'trae-cn', 'qwen-code', 'kimi-code', 'codebuddy', 'qoder', 'workbuddy', 'doubao')
ALIASES = {'豆包':'doubao', '豆包工作':'doubao', 'claude':'claude-code', 'gemini':'gemini-cli','qwen':'qwen-code',
           'kimi':'kimi-code','trae':'trae-cn','codebuddy-code':'codebuddy'}
FLAGS = {
    'trae-cn': ('TRAE_CN_AGENT',),
    'qwen-code': ('QWEN_CODE','QWEN_CODE_SESSION_ID'),
    'kimi-code': ('KIMI_CODE_SESSION_ID',),
    'codebuddy': ('CODEBUDDY_CODE','CODEBUDDY_SESSION_ID'),
    'workbuddy': ('WORKBUDDY_SESSION_ID','WORKBUDDY_AGENT_ID'),
    'qoder': ('QODER_AGENT','QODER_SESSION_ID'),
    'codex': ('CODEX_THREAD_ID','CODEX_SESSION_ID','CODEX_SHELL','CODEX_CI'),
    'claude-code': ('CLAUDECODE','CLAUDE_CODE_ENTRYPOINT','CLAUDE_CODE_SESSION_ID'),
    'cursor': ('CURSOR_AGENT','CURSOR_TRACE_ID','CURSOR_CLI','CURSOR_AGENT_ID'),
    'gemini-cli': ('GEMINI_CLI','GEMINI_CLI_SESSION_ID','GEMINI_CLI_IDE_SERVER_PORT'),
    'openclaw': ('OPENCLAW_SESSION_ID','OPENCLAW_AGENT_ID','OPENCLAW_GATEWAY_PORT'),
}
CONFIG = {'kimi-code':'KIMI_CODE_HOME','codex':'CODEX_HOME','claude-code':'CLAUDE_CONFIG_DIR','openclaw':'OPENCLAW_STATE_DIR'}


def roots(home, env):
    def config(agent, default):
        value = env.get(CONFIG[agent])
        if not value:
            return home/default
        path = Path(value).expanduser()
        # Do not interpret relative configuration as permission to write into a project.
        return path

    return {'codex':config('codex','.codex'),
            'claude-code':config('claude-code','.claude'),
            'trae-cn':home/'.trae-cn',
            'qwen-code':home/'.qwen',
            'kimi-code':config('kimi-code','.kimi-code'),
            'codebuddy':home/'.codebuddy',
            'workbuddy':home/'.workbuddy',
            'qoder':home/'.qoder',
            'cursor':home/'.cursor',
            'gemini-cli':home/'.gemini',
            'openclaw':config('openclaw','.openclaw')}


def canonical(value):
    key=value.strip().lower()
    key=ALIASES.get(key,key)
    if key not in AGENTS:
        raise ValueError('未知 Agent。可选 '+', '.join(AGENTS))
    return key


def choose(candidates, interactive):
    choices=list(candidates) or list(AGENTS)
    if interactive:
        for n,agent in enumerate(choices,1):
            print(f'{n}. {agent}')
        try:
            answer=input('请选择目标 Agent 编号，回车取消：').strip()
        except EOFError:
            answer=''
        if answer in [str(i) for i in range(1,len(choices)+1)]:
            return choices[int(answer)-1]
    raise ValueError('无法唯一识别 Agent，未写入文件。请使用 --agent 指定 '+', '.join(AGENTS))


def resolve(request='auto', *, root=None, home=None, env=None, interactive=False, doubao_dir=None):
    home=Path.home() if home is None else Path(home)
    env=os.environ if env is None else env
    if doubao_dir is not None:
        if request != 'auto' and canonical(request) != 'doubao':
            raise ValueError('--doubao-dir 仅适用于豆包。')
        request='doubao'
    if (request=='auto' and root is not None and root.name==NAME
            and (root.parent.name=='.user_skills' or root.parent==home/'Doubao'/'skills')):
        # Never redirect an installed profile's self-update to a different profile.
        current,_=doubao_install.locate(home,env,NAME,directory=root.parent)
        return 'doubao',current,'installation'
    dirs=roots(home,env)
    direct={agent:folder/'skills'/NAME for agent,folder in dirs.items()}
    shared=home/'.agents'/'skills'/NAME
    if request=='auto':
        request=env.get('REPORT_SKILL_AGENT') or 'auto'
    if request!='auto':
        agent,reason=canonical(request),'explicit'
    else:
        if root==shared:
            return 'shared',shared,'installation'
        installed=[a for a,path in direct.items() if root==path]
        active=[a for a,keys in FLAGS.items()
                if any(env.get(k,'').lower() not in ('','false','0','no') for k in keys)]
        configured=[a for a,key in CONFIG.items() if env.get(key)]
        present=[a for a,p in dirs.items() if p.is_dir()]
        if not (installed or active or configured) and doubao_install.discover(home,env):
            present.append('doubao')
        for options,reason in ((installed,'installation'),(active,'session'),
                               (configured,'configuration'),(present,'directory')):
            if options:
                agent=options[0] if len(options)==1 else choose(options,interactive)
                break
        else:
            agent,reason=choose([],interactive),'selection'

    if agent=='doubao':
        target,reason=doubao_install.locate(home,env,NAME,root,doubao_dir,interactive)
        return agent,target,reason
    target=direct[agent]
    if not target.is_absolute():
        raise ValueError('请将技能配置目录设置为绝对路径。')
    # Preserve an existing Codex installation and custom CODEX_HOME. Modern Codex
    # discovers ~/.agents/skills. Avoid a second copy where other tools read it.
    if agent=='codex' and not env.get('CODEX_HOME') and not os.path.lexists(target):
        target=shared
    elif (agent in ('cursor','gemini-cli','qwen-code') or
          (agent=='kimi-code' and not env.get('KIMI_CODE_HOME')) or
          (agent=='openclaw' and not env.get('OPENCLAW_STATE_DIR'))):
        if os.path.lexists(shared) and not os.path.lexists(target):
            target=shared
        elif os.path.lexists(shared) and os.path.lexists(target) and root!=target:
            raise ValueError('专用目录和共享目录中均有同名技能，请先核对重复安装。')
    return agent,target,reason


def select(request,root,allow_prompt=True,doubao_dir=None):
    prompt=(allow_prompt and sys.stdin.isatty() and not os.environ.get('SKILL_NONINTERACTIVE'))
    return resolve(request,root=root,interactive=prompt,doubao_dir=doubao_dir)
