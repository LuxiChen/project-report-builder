"""Run without network access, real agent directories or credentials."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.agent_install import NAME, resolve
import manage


class Discovery(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)/'示例 home'
        self.home.mkdir()

    def locate(self,request='auto',**env):
        return resolve(request,home=self.home,env=env)

    def folder(self,name):
        return self.home/name/'skills'/NAME

    def test_runtime_markers(self):
        for key,agent,directory in [
            ('CODEX_THREAD_ID','codex','.agents'), ('CLAUDECODE','claude-code','.claude'),
            ('CURSOR_AGENT','cursor','.cursor'), ('GEMINI_CLI','gemini-cli','.gemini'),
            ('OPENCLAW_SESSION_ID','openclaw','.openclaw')]:
            with self.subTest(agent=agent):
                self.assertEqual((agent,self.folder(directory),'session'),self.locate(**{key:'1'}))
        self.assertEqual(list(self.home.iterdir()),[])

    def test_explicit_wins(self):
        self.assertEqual(self.locate('claude',CODEX_THREAD_ID='1',REPORT_SKILL_AGENT='cursor')[0],'claude-code')
        self.assertEqual(self.locate(REPORT_SKILL_AGENT='gemini',CURSOR_AGENT='1')[0],'gemini-cli')

    def test_legacy_codex(self):
        path=self.folder('.codex')
        path.mkdir(parents=True)
        self.assertEqual(self.locate('codex')[1],path)
        self.assertEqual(resolve(home=self.home,root=path,env={'CURSOR_AGENT':'1'})[1],path)

    def test_custom_roots(self):
        for name,key in [('codex','CODEX_HOME'),('claude-code','CLAUDE_CONFIG_DIR'),('openclaw','OPENCLAW_STATE_DIR')]:
            self.assertEqual(self.locate(**{key:str(self.home/'custom')})[:2],(name,self.folder('custom')))
            with self.assertRaises(ValueError):
                self.locate(name,**{key:'relative'})

    def test_no_guess_from_key_or_false_flag(self):
        with self.assertRaises(ValueError):
            self.locate(CURSOR_AGENT='false',GEMINI_API_KEY='unused')

    def test_one_directory_only(self):
        (self.home/'.cursor').mkdir()
        self.assertEqual(self.locate()[0],'cursor')
        (self.home/'.gemini').mkdir()
        with self.assertRaises(ValueError):
            self.locate()

    def test_ambiguous_session(self):
        with self.assertRaises(ValueError):
            self.locate(CLAUDECODE='1',CURSOR_AGENT='1')

    def test_shared_reuse(self):
        shared=self.folder('.agents')
        shared.mkdir(parents=True)
        for name in ['gemini','cursor','openclaw','codex']:
            self.assertEqual(self.locate(name)[1],shared)
        self.assertEqual(self.locate('claude')[1],self.folder('.claude'))

    def test_two_copies(self):
        self.folder('.agents').mkdir(parents=True)
        self.folder('.cursor').mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.locate('cursor')

    def test_missing_update(self):
        with patch.object(manage,'run') as run:
            with self.assertRaises(ValueError):
                manage.install(self.folder('.cursor'),update_only=True)
            run.assert_not_called()
        self.assertEqual(list(self.home.iterdir()),[])

    def test_existing_nonrepo(self):
        folder=self.folder('.gemini')
        folder.mkdir(parents=True)
        marker=folder/'SKILL.md'
        marker.write_text('local',encoding='utf8')
        with self.assertRaises(ValueError):
            manage.install(folder)
        self.assertEqual(marker.read_text('utf8'),'local')


if __name__=='__main__':
    unittest.main()
