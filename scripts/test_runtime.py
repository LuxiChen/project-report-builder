"""No network or global changes in runtime tests."""
import hashlib
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import runtime


class Runtime(unittest.TestCase):
    def test_manifest(self):
        for system in ('win','darwin','linux'):
            for cpu in ('arm64','x64'):
                for app in ('python','node'):
                    digest,url=runtime.pinned(app,system+'-'+cpu)
                    self.assertEqual(len(digest),64)
                    self.assertTrue(url.startswith('https://github.com/astral-sh/python-build-standalone/' if app=='python' else 'https://nodejs.org/dist/'))
                    self.assertIn(cpu if app=='node' else {'x64':'x86_64','arm64':'aarch64'}[cpu],url)

    def test_no_network_for_existing_node(self):
        with patch.object(runtime.shutil,'which',return_value='node'),patch.object(runtime,'suitable',return_value=True),patch.object(runtime,'fetch') as fetch:
            self.assertEqual(runtime.ensure_node(),Path('node'))
            fetch.assert_not_called()

    def test_reject_bad_digest(self):
        url='https://nodejs.org/dist/mock.zip'
        with tempfile.TemporaryDirectory() as tmp:
            raw=io.BytesIO(b'bad package')
            raw.geturl=lambda:url
            with patch.object(runtime.urllib.request,'urlopen',return_value=raw), self.assertRaises(ValueError):
                runtime.fetch(url,hashlib.sha256(b'expected package').hexdigest(),Path(tmp)/'node.pkg')

    def test_only_node_and_license(self):
        for kind in ('zip','tar.gz'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                pkg=root/'test.pkg'
                if kind=='zip':
                    with zipfile.ZipFile(pkg,'w') as z:
                        for name in ('node.exe','LICENSE','ignored'):
                            z.writestr('node-test/'+name,b'fixture')
                else:
                    with tarfile.open(pkg,'w:gz') as t:
                        for name in ('bin/node','LICENSE','ignored'):
                            item=tarfile.TarInfo('node-test/'+name)
                            item.size=7
                            t.addfile(item,io.BytesIO(b'fixture'))
                runtime.unpack(pkg,'https://nodejs.org/dist/node-test.'+kind,root)
                self.assertEqual({p.name for p in root.iterdir()},{'test.pkg','LICENSE','node.exe' if kind=='zip' else 'node'})

    def test_entrypoint_boundaries(self):
        with self.assertRaises(ValueError):
            runtime.main(['../manage.py'])


if __name__=='__main__':
    unittest.main()
