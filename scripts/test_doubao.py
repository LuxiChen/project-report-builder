"""Use isolated local layouts. No real Doubao profile or network access."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.agent_install import NAME, resolve
from scripts.doubao_install import support_home
from scripts import zip_install as z
from test_zip_install import archive


class Doubao(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name).resolve()/'示例 home'
        self.home.mkdir()

    def locate(self, request='doubao', **kwargs):
        return resolve(request,home=self.home,env=kwargs.pop('env',{}),**kwargs)

    def profile(self, base, product='Doubao', profile='Default'):
        directory = base/profile/('.'+product.lower())/'agent_mode'/'workspace'/'.user_skills'
        directory.mkdir(parents=True)
        return directory

    def test_windows_embedded(self):
        d=self.profile(self.home/'AppData/Local/Doubao/User Data')
        self.assertEqual(self.locate('豆包')[:2],('doubao',d/NAME))
        self.assertEqual(self.locate('auto')[:2],('doubao',d/NAME))
        self.assertFalse((d/NAME).exists())

    def test_windows_standalone_redirected(self):
        d=self.profile(self.home/'custom/DoubaoWork','DoubaoWork','Profile 2')
        env={'APPDATA':str(self.home/'custom'),'CODEX_THREAD_ID':'other'}
        self.assertEqual(self.locate('豆包工作',env=env)[:2],('doubao',d/NAME))
        self.assertEqual(self.locate('auto',env=env)[0],'codex')

    def test_mac_multiple_and_profile_pinning(self):
        root=self.home/'Library/Application Support'
        d=self.profile(root/'Doubao')
        other=self.profile(root/'DoubaoWork','DoubaoWork')
        with self.assertRaisesRegex(ValueError,'--doubao-dir'):
            self.locate()
        self.assertEqual(self.locate(doubao_dir=other)[1],other/NAME)
        (d/NAME).mkdir()
        env={'REPORT_SKILL_AGENT':'cursor'}
        self.assertEqual(self.locate('auto',root=d/NAME,env=env),('doubao',d/NAME,'installation'))
        self.assertNotEqual(support_home(d/NAME),support_home(other/NAME))
        self.assertFalse((other/NAME).exists())

    def test_same_product_multiple_profiles(self):
        base=self.home/'AppData/Local/DoubaoWork/User Data'
        self.profile(base,'DoubaoWork')
        selected=self.profile(base,'DoubaoWork','Profile 1')
        with self.assertRaises(ValueError):
            self.locate()
        self.assertEqual(self.locate(doubao_dir=selected)[1],selected/NAME)

    def test_never_guess_or_install_to_builtin(self):
        with self.assertRaises(ValueError):
            self.locate()
        old=self.home/'Doubao/skills'
        old.mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.locate()
        self.assertEqual(self.locate(doubao_dir=old)[1],old/NAME)
        builtin=self.home/'AppData/Local/Doubao/User Data/Default/.doubao/agent_mode/workspace/.skills'
        builtin.mkdir(parents=True)
        for directory in (builtin,Path('relative'),self.home/'skills',builtin.parent/'.user_skills'):
            with self.assertRaises(ValueError):
                self.locate(doubao_dir=directory)
        with self.assertRaises(ValueError):
            self.locate('workbuddy',doubao_dir=old)
        self.assertFalse((builtin/NAME).exists())

    def test_install_daily_upgrade_and_backup(self):
        selected=self.profile(self.home/'AppData/Local/Doubao/User Data')
        target=self.locate()[1]
        calls=[]
        def validate(stage,destination):
            self.assertTrue((stage/'SKILL.md').is_file())
            self.assertEqual(destination,target)
            calls.append(destination)
        with patch('sys.stdout',new=io.StringIO()),patch.object(Path,'home',return_value=self.home), \
             patch.dict(os.environ,{'REPORT_SKILL_NO_AUTO_UPDATE':'0'}), \
             patch.object(z,'download',side_effect=[archive(),archive('v2')]) as fetch:
            z.install_zip(target,validate)
            def update():
                z.install_zip(self.locate('auto',root=target)[1],validate,True)
            z.automatic(target,update)
            self.assertEqual(fetch.call_count,1)
            os.utime(target/z.MARK,(10,10))
            z.automatic(target,update)
            z.automatic(target,update)
            self.assertEqual(fetch.call_count,2)
            self.assertEqual(len(calls),2)
            self.assertEqual((target/'manage.py').read_text(),'v2')
            backups=list((support_home(target)/'skill-backups').rglob('manage.py'))
            self.assertEqual(len(backups),1)
            self.assertEqual(backups[0].read_text(),'v1')
            self.assertFalse(backups[0].is_relative_to(selected.parent))
            z.read_state(target)


if __name__=='__main__':
    unittest.main()
