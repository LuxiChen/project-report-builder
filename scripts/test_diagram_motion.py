"""Offline regression tests for opt-in drawing layers. No project assets required."""
from pathlib import Path
import unittest
import tempfile
from diagram_layers import safe_svg, extract, decide
from diagram_motion import item, prepare, verify, options
import pymupdf as pdf


class Layers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.cache = self.dir / 'cache'
        self.src = self.dir / 'drawing.pdf'
        with pdf.open() as base, pdf.open() as art:
            p = base.new_page(width=200, height=100)
            p.draw_rect((10, 10, 185, 90), width=2)
            p.draw_line((20, 60), (80, 10))
            for i in range(2):
                dest = art.new_page(width=200, height=100)
                dest.show_pdf_page(dest.rect, base, 0)
                if i:
                    continue
                for x in [23, 90, 165]:
                    dest.draw_rect((x, 30, x+12, 55), fill=(1, 0, 0))
                dest.insert_text((20, 70), 'A')
            art.save(self.src)

    def test_cache(self):
        out, m, cached = extract(self.src, self.cache, 'roads')
        self.assertFalse(cached)
        self.assertIn('paths.svg', m['checksums'])
        self.assertTrue(extract(self.src, self.cache, 'roads')[2])
        self.assertNotEqual(out, extract(self.src, self.cache, 'wipe')[0])
        (out/'base.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            extract(self.src, self.cache, 'roads')

    def test_flattened_and_bad_page(self):
        for page in [2, 3]:
            with self.assertRaises(ValueError):
                extract(self.src, self.cache, number=page)

    def test_materials(self):
        for parts in [[], [33, 67]]:
            _, meta, _ = extract(self.src, self.cache, 'materials', parts=parts)
            self.assertEqual(3, len(meta['states']))
        with self.assertRaises(ValueError):
            extract(self.src, self.cache, 'materials', parts=[75, 22])

    def test_guard(self):
        page = dict(settings={'版式':'分层分析'}, images=[item(self.src, '说明')])
        self.assertEqual([], prepare(page, self.cache))
        verify(page)
        self.src.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            verify(page)

    def test_raster_layout_and_phase(self):
        out, _, _ = extract(self.src, self.cache)
        files = [item(out/'base.png','底图'), item(out/'full.png','方案')]
        page = dict(settings={'版式':'分户平面'}, images=files)
        prepare(page, self.cache)
        self.assertNotIn('diagram', page)
        page['settings']['首图'] = '底图'
        prepare(page, self.cache)
        self.assertEqual('plan', page['diagram']['mode'])
        page['settings'] = {'版式':'分期策略','分区标注':'a@10,50'}
        prepare(page, self.cache)
        self.assertEqual([['a',10,50]], page['diagram']['labels'])
        page['settings']['分区标注'] = 'a@120,50'
        with self.assertRaises(ValueError):
            prepare(page, self.cache)

    def test_svg(self):
        def drawing(markup):
            return safe_svg('<svg viewBox="0 0 200 100">'+markup+'</svg>', 's4-')
        self.assertIn('href="#s4-a"', drawing('<path id="a"/><use href="#a"/>'))
        for invalid in ('<script/>','<image href="https://invalid.test"/>','<path onload="x"/>'):
            with self.assertRaises(ValueError):
                drawing(invalid)

    def test_profile_scope(self):
        self.assertEqual('freight', decide('auto','交通流线 · 货物流线'))
        cfg = {'版式':'效果图','动效':'交通流线'}
        options(cfg)
        self.assertEqual('效果图', cfg['版式'])
        cfg['版式'] = '分析图'
        options(cfg)
        self.assertEqual('交通流线', cfg['版式'])


if __name__ == '__main__':
    unittest.main()
