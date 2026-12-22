"""Offline checks for incremental previews, launchers and a complete report build."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import manage
import runtime
import outline_sync as sync


class LeanWorkflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()

    def invoke(self, script, *args, code=0):
        job = subprocess.run([sys.executable, '-B', str(ROOT/'scripts'/script), *map(str, args)],
                             cwd=self.work, capture_output=True, encoding='utf8',
                             env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf8'})
        self.assertEqual(job.returncode, code, job.stdout + job.stderr)
        return job.stdout

    def pipeline(self, *args, code=0):
        return self.invoke('report_pipeline.py', *args, code=code)

    def test_patch_and_tables_render_together(self):
        (self.work/'outline.md').write_text(
            '---\nproject_name_zh: 示例\nphase_zh: 演示\n---\n# 数据 / DATA\n'
            '## 总图\n### 页面设置\n- 版式：总平面图\n- 页面标识：first\n'
            '### 图片\n![平面](court.svg)\n### 表格附件\n- [分项](data.csv)\n'
            '## 补充\n### 页面设置\n- 版式：原生表格\n- 页面标识：second\n'
            '### 表格附件\n- [补充](more.csv)\n', encoding='utf8')
        (self.work/'court.svg').write_bytes((ROOT/'assets/reference-site/images/court.svg').read_bytes())
        for name, value in [('data', '123.45'), ('more', '678.90')]:
            (self.work/(name+'.csv')).write_text('项目,数量\n示例项目,'+value+'\n',encoding='utf8')
            self.invoke('extract_tables.py', name+'.csv', '--output', name+'.json')
        self.pipeline('prepare', '--outline', 'outline.md', '--workspace', 'work', code=10)
        plan = self.work/'work'/'report-plan.json'
        before = plan.read_bytes()
        revised = self.work/'approved.json'
        (self.work/'patch.json').write_text(json.dumps({'pages':{'first':{'title':'修订后的标题'}}}),encoding='utf8')
        self.pipeline('resolve','--plan',plan,'--patch','patch.json','--table','first','data.json','0',
                      '--table','second','more.json','all','--output',revised)
        self.assertEqual(plan.read_bytes(), before)
        self.pipeline('build','--plan',revised,'--output','site')
        markup = (self.work/'site'/'index.html').read_text('utf8')
        for key, value in [('first','123.45'), ('second','678.90')]:
            section = markup.split('data-page-id="'+key+'"',1)[1].split('</section>',1)[0]
            self.assertIn('<table',section)
            self.assertIn(value,section)
            if key == 'first':
                self.assertIn('修订后的标题',section)
                self.assertIn('technical-index-panel', section)
        self.assertEqual((self.work/'site'/'report-plan.json').read_bytes(),revised.read_bytes())

    def test_partial_failure_keeps_original(self):
        data = {'pages':[{'id':'a','type':'native-table'}]}
        plan = self.work/'plan.json'
        plan.write_text(json.dumps(data),encoding='utf8')
        patch_file = self.work/'patch.json'
        patch_file.write_text('{"pages":{"a":{"title":"changed"}}}',encoding='utf8')
        table = self.work/'table.json'
        table.write_text('{"tables":[{"headers":["Name"],"rows":[["entry"]]}]}',encoding='utf8')
        out = self.work/'out.json'
        cmd = ['resolve','--plan',plan,'--output',out]
        for args in [['--patch',patch_file,'--table','a',table,'8'],
                     ['--table','a',table,'0','--table','a',table,'0'],
                     ['--table','a',table,'0','--table','missing',table,'0']]:
            self.pipeline(*cmd,*args,code=20)
            self.assertFalse(out.exists())
        self.assertEqual(json.loads(plan.read_text('utf8')), data)
        self.pipeline(*cmd,'--table','a',table,'0')
        saved = out.read_bytes()
        self.pipeline(*cmd,'--patch',patch_file,code=20)
        self.assertEqual(out.read_bytes(), saved)
        patch_file.write_text('{"pages":{"a":{"table":{}}}}',encoding='utf8')
        self.pipeline('resolve','--plan',plan,'--patch',patch_file,'--output','bad.json',code=20)
        self.assertFalse((self.work/'bad.json').exists())

    def test_preview_and_full_recheck(self):
        site = self.work/'site'
        site.mkdir()
        (site/'index.html').write_text('<div id="deck"><section class="slide" data-page-id="a">'
                                       '<img src="demo.png"></section></div>',encoding='utf8')
        image = site/'demo.png'
        image.write_bytes(b'first')
        md = self.work/'doc.md'
        cache = self.work/'preview'
        raw = sync.audit(site,md,'# title','record')[1]
        md.write_text(raw,encoding='utf8')
        args = ['outline_sync.py','inspect','--site',site,'--outline',md,'--asset','demo.png']
        compact = json.loads(self.invoke(*args,'--cache-dir',cache))
        verbose = json.loads(self.invoke(*args,'--full'))
        self.assertEqual(compact['uses'],[1])
        self.assertNotIn('inventory',compact)
        self.assertEqual(verbose['inventory'][0]['assets'],['demo.png'])
        with patch.object(sync,'file_hash',wraps=sync.file_hash) as spy:
            sync.audit(site,md,raw,'propose',cache_dir=cache)
            self.assertNotIn(image,[c.args[0] for c in spy.call_args_list])
            image.write_bytes(b'changed')
            result,_ = sync.audit(site,md,raw,'inspect',cache_dir=cache)
            self.assertEqual(result['modified'],['a'])
            for mode in ('record','check'):
                spy.reset_mock()
                result,_ = sync.audit(site,md,raw,mode,cache_dir=cache)
                self.assertIn(image,[c.args[0] for c in spy.call_args_list])
            self.assertTrue(result['errors'])

    def test_minimal_launcher(self):
        with patch.object(runtime,'ensure_node') as node, patch.object(manage,'interpreter',return_value=sys.executable) as py, patch.object(runtime.sp,'call',return_value=0):
            for script in ['outline_sync','apply_plan_patch','attach_table','validate_outline']:
                runtime.main(['scripts/'+script+'.py','--help'])
            runtime.main(['scripts/report_pipeline.py','resolve','--help'])
            node.assert_not_called()
            py.assert_not_called()
            runtime.main(['scripts/export_editable_pdf.py','--help'])
            py.assert_called_once_with(install=True,packages=('playwright','PyMuPDF'))
            node.assert_not_called()
            runtime.main(['scripts/report_pipeline.py','build','--help'])
            node.assert_called_once()

    def test_same_revision_skips_only_update(self):
        with patch('sys.stdout',new=io.StringIO()), patch.object(manage,'clean_checkout'), \
             patch.object(manage,'git',return_value='same'), patch.object(manage,'run'), \
             patch.object(manage,'validate_copy') as check:
            manage.install(self.work,update_only=True)
            check.assert_not_called()
            manage.install(self.work)
            check.assert_called_once_with(self.work,self.work)


if __name__ == '__main__':
    unittest.main()
