"""Exercise PDF integrity and partial updates offline using synthetic text."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf as pdf
from export_editable_pdf import add_sheet, merge_updates, read_edits, selected, verify


def sample(*texts):
    with pdf.open() as doc:
        for text in texts:
            page = doc.new_page(width=1440, height=810)
            if text:
                page.insert_text((40, 54), text, fontname="china-s", fontsize=25)
        return doc.tobytes()


class EditablePDFTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.out = self.tmp / "new.pdf"

    def test_select(self):
        self.assertEqual(selected(None, 3), [1, 2, 3])
        self.assertEqual(selected("3, 1-2,2", 4), [3, 1, 2])
        for spec in ("2-1", "1,0", "1-6", "2,", "-1"):
            with self.assertRaises(ValueError):
                selected(spec, 4)

    def test_editor_json(self):
        path = self.tmp / "edits.json"
        changes = {"field-1": "新标题"}
        path.write_text(json.dumps({"version": 2, "content": changes}), "utf-8-sig")
        self.assertEqual(read_edits(path), changes)
        path.write_text('{"content": [1]}', "utf-8")
        with self.assertRaises(ValueError):
            read_edits(path)

    def test_native_text_in_both_sizes(self):
        for size in ("screen", "a3"):
            with self.subTest(size=size), pdf.open() as doc:
                add_sheet(doc, sample("示例汇报"), size)
                path = self.tmp / (size + ".pdf")
                doc.save(path)
                self.assertEqual(verify(path, [(2, ["示例汇报"])], size), 4)
                with self.assertRaises(ValueError):
                    verify(path, [(2, ["缺失文字"])], size)

    def test_reject_blank_or_extra_sheets(self):
        self.out.write_bytes(sample(""))
        with redirect_stderr(StringIO()), self.assertRaises(ValueError):
            verify(self.out, [(1, [])], "screen")
        with pdf.open() as doc, self.assertRaises(ValueError):
            add_sheet(doc, sample("甲", "乙"), "screen")

    def test_replace_two_pages_out_of_order(self):
        base = self.tmp / "base.pdf"
        original = sample("甲", "乙", "丙", "丁")
        base.write_bytes(original)
        with pdf.open(stream=sample("末页", "次页"), filetype="pdf") as changes:
            merge_updates(base, changes, [4, 2], 4, self.out)
        self.assertEqual(base.read_bytes(), original)
        self.assertEqual(verify(self.out, [(4, ["末页"]), (2, ["次页"])], "screen", 4), 4)
        with pdf.open(base) as old, pdf.open(self.out) as new:
            for i in (0, 2):
                self.assertEqual(old[i].get_pixmap().samples, new[i].get_pixmap().samples)

    def test_reject_different_base_length_or_size(self):
        base = self.tmp / "base.pdf"
        base.write_bytes(sample("甲"))
        with pdf.open() as changes:
            add_sheet(changes, sample("乙"), "a3")
            for count in (1, 2):
                with self.assertRaises(ValueError):
                    merge_updates(base, changes, [1], count, self.out)
        self.assertFalse(self.out.exists())
