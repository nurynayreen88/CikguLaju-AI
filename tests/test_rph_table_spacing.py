from io import BytesIO
import unittest
from docx import Document
from docx.shared import Pt
from web.rph_table_spacing import apply_rph_line_spacing, only_title_and_tables

class TableSpacingTest(unittest.TestCase):
    def test_title_only_even_gaps_and_identical_tables(self):
        d=Document()
        d.add_paragraph("RANCANGAN PENGAJARAN HARIAN")
        d.add_paragraph("KP2027 Tahun 1")
        for n in range(4):
            t=d.add_table(1,2)
            t.cell(0,0).text="Semakan "+str(n)
            t.cell(0,1).text="Rujukan buku teks hlm. 6 tetap dalam jadual."
            if n<3:
                p=d.add_paragraph(" ")
                p.paragraph_format.line_spacing=Pt(n+2)
        d.add_paragraph("Rujukan DK rasmi")
        d.sections[0].footer.paragraphs[0].text="CikguLaju • KP2027"
        o=BytesIO();d.save(o)
        old=[t._tbl.xml for t in Document(BytesIO(o.getvalue())).tables]
        n=Document(BytesIO(only_title_and_tables(o.getvalue())))
        self.assertEqual([p.text for p in n.paragraphs if p.text.strip()],["RANCANGAN PENGAJARAN HARIAN"])
        self.assertEqual([p.paragraph_format.line_spacing.pt for p in n.paragraphs if not p.text.strip()],[5,5,5])
        self.assertEqual([t._tbl.xml for t in n.tables],old)
        self.assertEqual(n.sections[0].footer.paragraphs[0].text,"")

    def test_line_spacing_leaves_the_title_and_gap_unchanged(self):
        d = Document()
        d.add_paragraph("Rancangan Pengajaran Harian")
        for _ in range(4):
            t = d.add_table(1, 2)
            p = t.cell(0, 0).paragraphs[0]
            p.add_run("Tindakan pertama.").bold = True
            p.add_run().add_break()
            p.add_run("Tindakan kedua.")
            p.paragraph_format.space_after = Pt(3)
            d.add_paragraph().paragraph_format.line_spacing = Pt(5)
        buf = BytesIO()
        d.save(buf)
        for val in (1.2, 1.5):
            out = Document(BytesIO(apply_rph_line_spacing(buf.getvalue(), line_spacing=val)))
            self.assertEqual([p._p.xml for p in d.paragraphs], [p._p.xml for p in out.paragraphs])
            for t in out.tables:
                p = t.cell(0, 0).paragraphs[0]
                self.assertEqual(p.text, "Tindakan pertama.\nTindakan kedua.")
                self.assertTrue(p.runs[0].bold)
                self.assertEqual(p.paragraph_format.line_spacing, val)
                self.assertEqual(p.paragraph_format.space_after.pt, 3)
                self.assertIsNone(t.cell(0, 1).paragraphs[0].paragraph_format.line_spacing)

if __name__=="__main__":
    unittest.main()
