from io import BytesIO
import unittest
from docx import Document
from docx.shared import Pt
from web.rph_table_spacing import only_title_and_tables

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
if __name__=="__main__":
    unittest.main()
