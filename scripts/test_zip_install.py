"""Offline installation, upgrade, isolation and recovery checks."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import manage
from scripts import zip_install as z
from scripts.agent_install import resolve


def archive(version='v1',extra=None):
    data=io.BytesIO()
    files={'SKILL.md':'---\nname: '+z.NAME+'\n---\n','manage.py':version,
           'scripts/zip_install.py':version,'requirements.txt':'','README.md':version}
    if extra:
        files.update(extra)
    with zipfile.ZipFile(data,'w') as obj:
        for path,content in files.items():
            obj.writestr(z.NAME+'-main/'+path,content)
    return data.getvalue()


class Installation(unittest.TestCase):
    def setUp(self):
        output=patch('sys.stdout',new=io.StringIO())
        output.start()
        self.addCleanup(output.stop)
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.dst=self.home/'.workbuddy'/'skills'/z.NAME
        self.validate=lambda stage,target:None

    def install(self,version='v1',validate=None):
        with patch.object(z,'download',return_value=archive(version)):
            z.install_zip(self.dst,validate or self.validate)

    def test_domestic_targets(self):
        for tool,directory in [('workbuddy','.workbuddy'),('trae-cn','.trae-cn'),
                               ('qwen-code','.qwen'),('kimi-code','.kimi-code'),
                               ('codebuddy','.codebuddy'),('qoder','.qoder')]:
            with self.subTest(tool=tool):
                self.assertEqual(resolve(tool,home=self.home,env={})[1],self.home/directory/'skills'/z.NAME)
        (self.home/'.workbuddy').mkdir()
        self.assertEqual(resolve(home=self.home,env={})[1],self.dst)
        (self.home/'.codebuddy').mkdir()
        with self.assertRaises(ValueError):
            resolve(home=self.home,env={})
        self.assertEqual(resolve(home=self.home,env={'REPORT_SKILL_AGENT':'workbuddy'})[1],self.dst)

    def test_without_git(self):
        with patch.object(manage.shutil,'which',return_value=None),patch.object(manage,'install_zip') as do:
            manage.deploy(self.dst,'auto',False)
            do.assert_called_once_with(self.dst,manage.validate_copy,False,archive=None)

    def test_git_unreachable(self):
        with patch.object(manage.shutil,'which',return_value='git'),patch.object(manage,'run',side_effect=OSError),patch.object(manage,'install_zip') as do:
            manage.deploy(self.dst,'auto',False)
            do.assert_called_once_with(self.dst,manage.validate_copy,False,archive=None)

    def test_preserve_zip_after_git_installed(self):
        self.install()
        with patch.object(manage.shutil,'which',return_value='git'),patch.object(manage,'install_zip') as do:
            manage.deploy(self.dst,'auto',True)
            do.assert_called_once()

    def test_fresh_archive_reused_without_download(self):
        local=self.home/'skill.zip'
        local.write_bytes(archive())
        source=self.home/'bootstrap'
        z.unpack(local.read_bytes(),source)
        checked=[]
        with patch.object(z,'__file__',str(source/'scripts'/'zip_install.py')), patch.object(z,'download') as fetch:
            z.install_zip(self.dst,lambda stage,target:checked.append(target),archive=local)
            self.assertEqual(checked,[self.dst])
            z.read_state(self.dst)
            with self.assertRaises(ValueError):
                z.install_zip(self.dst,self.validate,archive=local)
            local.write_bytes(archive('unexpected'))
            with self.assertRaises(ValueError):
                z.install_zip(self.home/'other',self.validate,archive=local)
            fetch.assert_not_called()
        self.assertFalse((self.home/'other').exists())

    def test_update_and_backup(self):
        self.install()
        self.install('v2')
        self.assertEqual((self.dst/'manage.py').read_text(),'v2')
        copies=list((self.home/'.workbuddy'/'skill-backups').rglob('manage.py'))
        self.assertEqual(len(copies),1)
        self.assertEqual(copies[0].read_text(),'v1')
        with patch.object(z,'download',return_value=archive('v2')):
            z.install_zip(self.dst,lambda *a:self.fail('unchanged'),True)
        z.read_state(self.dst)

    def test_reject_unsafe_archive(self):
        for name in ['../escape','C:/escape','scripts/../../escape','SKILL.MD','.git/config']:
            with tempfile.TemporaryDirectory(dir=self.home) as d, self.assertRaises(ValueError):
                z.unpack(archive(extra={name:'no'}),Path(d)/z.NAME)
        self.assertFalse((self.home/'escape').exists())

    def test_protect_custom_and_git(self):
        self.dst.mkdir(parents=True)
        for f in ['local','.git']:
            (self.dst/f).touch()
            with self.assertRaises(ValueError):
                self.install()
            self.assertTrue((self.dst/f).exists())

    def test_changed_file(self):
        self.install()
        (self.dst/'README.md').write_text('modified')
        with self.assertRaises(ValueError):
            self.install('v2')
        self.assertEqual((self.dst/'README.md').read_text(),'modified')

    def test_failed_validation(self):
        self.install()
        def reject(*args):raise RuntimeError('broken')
        with self.assertRaises(RuntimeError):
            self.install('v2',reject)
        self.assertEqual((self.dst/'manage.py').read_text(),'v1')
        z.read_state(self.dst)

    def test_interrupted_replacement(self):
        self.install()
        replace=os.replace
        def fail(src,dst):
            if dst.name=='manage.py':raise OSError('locked')
            return replace(src,dst)
        with patch.object(os,'replace',side_effect=fail),self.assertRaises(OSError):
            self.install('v2')
        z.read_state(self.dst)
        self.assertEqual((self.dst/'README.md').read_text(),'v1')

    def test_daily(self):
        self.install()
        calls=[]
        def check():calls.append(True)
        with patch.dict(os.environ,{'REPORT_SKILL_NO_AUTO_UPDATE':'0'}):
            z.automatic(self.dst,check)
            self.assertEqual(calls,[])
            os.utime(self.dst/z.MARK,(100,100))
            z.automatic(self.dst,check)
            z.automatic(self.dst,check)
            self.assertEqual(calls,[True])
            os.utime(self.dst/z.MARK,(100,100))
            with patch.dict(os.environ,{'REPORT_SKILL_NO_AUTO_UPDATE':'1'}):
                z.automatic(self.dst,check)
                self.assertEqual(calls,[True])


if __name__=='__main__':
    unittest.main()
