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

    def test_dense_profiles_keep_text_and_capped_cell_padding(self):
        from docx.oxml.ns import qn
        d = Document()
        d.add_paragraph("RANCANGAN PENGAJARAN HARIAN")
        for _ in range(4):
            t = d.add_table(1, 1)
            t.cell(0, 0).text = "Kekalkan kandungan asal."
            tc = t.cell(0, 0)._tc.get_or_add_tcPr()
            tc.append(__import__("docx").oxml.parse_xml(
                '<w:tcMar xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:top w:w="75" w:type="dxa"/><w:bottom w:w="20" w:type="dxa"/>'
                '</w:tcMar>'))
        buf = BytesIO()
        d.save(buf)
        w = Document(BytesIO(apply_rph_line_spacing(
            buf.getvalue(), line_spacing=1.15, max_body_v_padding_pt=1.75,
            page_vertical_margins_pt=(21, 20))))
        self.assertEqual(w.sections[0].top_margin.pt, 21)
        self.assertEqual(w.sections[0].bottom_margin.pt, 20)
        self.assertEqual([t.cell(0, 0).text for t in w.tables], ["Kekalkan kandungan asal."] * 4)
        self.assertEqual([t._tbl.xpath(".//w:tcMar/w:top")[0].get(qn("w:w"))
                          for t in w.tables], ["75", "35", "35", "35"])
        self.assertTrue(all(t._tbl.xpath(".//w:tcMar/w:bottom")[0].get(qn("w:w")) == "20"
                            for t in w.tables))

if __name__=="__main__":
    unittest.main()
