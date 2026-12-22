"""Behavioral tests for mixed managed/custom reports. No user files are read."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from outline_sync import audit, drift, inventory
from project_model import load_outline
from package_report import portable_outline
from validate_report import DeckParser
from analysis_views import bind_views

class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.md=self.root/'outline.md'
        self.site=self.root/'site'
        self.site.mkdir()
        self.doc='> 本大纲对应 3 页正式汇报\n# 说明\n第 2 页\n![图（第 3 页）](a.png)\n<!-- 第 99 页 -->\n'
        self.deck('abc')
        self.base=self.check(self.doc,'record')[1]

    def deck(self,ids):
        slides=''.join(f'<section class="slide" data-page-id="{i}" aria-label="{i}"><p data-edit-id="caption-{i}">{i}</p></section>' for i in ids)
        (self.site/'index.html').write_text('<div id="deck">'+slides+'</div>',encoding='utf8')

    def check(self,text,mode):
        return audit(self.site,self.md,text,mode)

    def test_insertion_and_renumber(self):
        self.deck('axbc')
        result,proposed=self.check(self.base,'propose')
        self.assertFalse(result['errors'])
        self.assertIn('对应 4 页',proposed)
        self.assertIn('第 3 页\n![图（第 4 页）]',proposed)
        self.assertIn('<!-- 第 99 页 -->',proposed)
        self.assertTrue(self.check(self.base,'check')[0]['errors'])
        rerecorded=self.check(proposed,'record')[1]
        self.assertFalse(self.check(rerecorded,'check')[0]['errors'])

    def test_paths_are_opaque(self):
        before=self.check('![第 2 页](images/第2页.jpg)\n'+chr(96)+'第 2 页'+chr(96),'record')[1]
        self.deck('acb')
        result,proposal=self.check(before,'propose')
        self.assertEqual(len(result['references']),1)
        self.assertIn('![第 3 页](images/第2页.jpg)',proposal)

    def test_ambiguous_shorthand(self):
        result,_=self.check('![P02](a.png)','record')
        self.assertEqual(result['review'][0]['manuallyCheckAbbreviatedReferences'],[1])

    def test_same_count(self):
        self.deck('acb')
        result,new=self.check(self.base,'propose')
        self.assertEqual(set(result['moved']),{'c','b'})
        self.assertIn('第 3 页\n![图（第 2 页）]',new)

    def test_deleted_target(self):
        self.deck('ac')
        self.assertTrue(any('deleted' in x for x in self.check(self.base,'propose')[0]['errors']))

    def test_parallel_edits(self):
        self.assertTrue(self.check(self.base.replace('说明','新说明'),'propose')[0]['errors'])

    def test_range_not_contiguous(self):
        old=self.check('第 1–2 页','record')[1]
        self.deck('acb')
        self.assertTrue(self.check(old,'propose')[0]['errors'])

    def test_local_saved_text(self):
        with (self.site/'index.html').open('a',encoding='utf8') as f:
            f.write('<template id="report-saved-text">{"content":{"caption-a":"rev"}}</template>')
        self.assertEqual(self.check(self.base,'check')[0]['modified'],['a'])
        p,_,saved,_=inventory(self.site)
        self.assertTrue(drift(self.site,p,saved))

    def test_sources_and_archive(self):
        self.md.write_text('---\nmap:\n  site_polygon:\n    - [1,2]\n    - [3,4]\n    - [5,6]\n---\n# 正文\n[片段](a.mp4)\n<!--\n# 旧稿\n![old](gone.png)\n-->',encoding='utf8')
        (self.root/'a.mp4').write_bytes(b'sample')
        model=load_outline(self.md)
        self.assertEqual(len(model['project']['map']['site_polygon']),3)
        self.assertEqual(len(model['chapters']),1)
        members={}
        text=portable_outline(self.md,self.root,members,[])
        self.assertIn('原始资料/视频/a.mp4',text)
        self.assertEqual(len(members),1)
        self.assertNotIn('gone.png',text)

    def test_external_targets_and_svg(self):
        p=DeckParser()
        p.feed('<button data-chapter-target="9"></button><div id="deck"><svg><image href="a.png"/></svg></div><template data-bridge="1-2" data-src="b.mp4"></template>')
        self.assertEqual(p.media,[('b.mp4','1-2')])
        self.assertIn('a.png',p.images)
        self.assertIn(('data-chapter-target','9'),p.targets)

    def test_review_renumber(self):
        review={'id':'review','body':'A','settings':{'版式':'意见索引','意见目标':'destination'}}
        bind_views([review,{'id':'new'},{'id':'destination'}])
        self.assertEqual(review['reviewLinks'],[['A','destination',2]])
        with self.assertRaises(ValueError):
            bind_views([review])

if __name__=='__main__':
    unittest.main()

