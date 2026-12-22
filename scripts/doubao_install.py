"""Find existing local Doubao task profiles. Never read preferences or chat data."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


def _directory(path):
    try:
        return (path.is_dir() and not path.is_symlink()
                and not (getattr(path.lstat(), 'st_file_attributes', 0) & 0x400))
    except OSError:
        return False


def is_workspace(directory):
    return (directory.parts[-4:] in (
        ('.doubao', 'agent_mode', 'workspace', '.user_skills'),
        ('.doubaowork', 'agent_mode', 'workspace', '.user_skills'))
        and all(_directory(p) for p in (directory, *directory.parents[:4])))


def discover(home, env):
    """Check only the user-skill directory in each known local profile."""
    found = []
    local = Path(env.get('LOCALAPPDATA') or home/'AppData'/'Local')
    roaming = Path(env.get('APPDATA') or home/'AppData'/'Roaming')
    for product in ('Doubao', 'DoubaoWork'):
        for root in (local/product/'User Data', roaming/product,
                     home/'Library'/'Application Support'/product):
            if not root.is_absolute() or not _directory(root):
                continue
            try:
                for profile in root.iterdir():
                    if not _directory(profile):
                        continue
                    folder = profile/('.'+product.lower())/'agent_mode'/'workspace'/'.user_skills'
                    if is_workspace(folder) and folder not in found:
                        found.append(folder)
            except OSError:
                continue
    return sorted(found)


def locate(home, env, name, root=None, directory=None, interactive=False):
    def valid(folder):
        if not folder.is_absolute() or '..' in folder.parts:
            return False
        if folder == home/'Doubao'/'skills':
            # Some desktop versions have this folder even when it is unused.
            return _directory(folder) and _directory(folder.parent)
        return is_workspace(folder)

    if directory is not None:
        folder = Path(directory).expanduser()
        if not valid(folder):
            raise ValueError('请指定已存在的豆包用户技能目录绝对路径。不要使用内置 .skills 目录。')
        return folder/name, 'explicit-directory'
    if root is not None and root.name == name and valid(root.parent):
        return root, 'installation'
    folders = discover(home, env)
    if not folders:
        raise ValueError('未找到豆包本地工作任务的 .user_skills。请先在本地电脑开始工作任务，'
                         '或用 --doubao-dir 指定客户端已确认的用户技能目录。')
    if len(folders) == 1:
        return folders[0]/name, 'workspace'
    if interactive:
        for i, folder in enumerate(folders, 1):
            print(f'{i}. {folder}')
        try:
            choice = input('请选择当前任务对应的豆包目录编号，回车取消：').strip()
        except EOFError:
            choice = ''
        if choice in map(str, range(1, len(folders)+1)):
            return folders[int(choice)-1]/name, 'selection'
    raise ValueError('检测到多个豆包工作目录，请用 --doubao-dir 指定当前任务的一个目录，未写入文件。\n'
                     + '\n'.join(map(str, folders)))


def support_home(target):
    """Keep long dependency trees and backup skills out of the task workspace."""
    if target.parent.name != '.user_skills':
        return target.parent.parent
    key = os.path.normcase(str(target.parent.resolve())).encode('utf8')
    return Path.home()/'.project-report-builder'/'doubao'/hashlib.sha256(key).hexdigest()[:16]
