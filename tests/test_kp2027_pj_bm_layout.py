from io import BytesIO
import unittest
import fitz
from docx import Document

from web.kp2027_pj_bm_layout import _RAW_LABELS, render, word_master

def fixture():
    f=Document()
    f.add_paragraph("Tajuk: Asas pergerakan")
    f.add_paragraph("Rujukan DK rasmi • PJ • P1.1.1")
    t=f.add_table(rows=15,cols=2)
    for row,label in zip(t.rows,_RAW_LABELS,strict=True):
        row.cells[0].text=label
        row.cells[1].text="Isi sah: "+label
    a=t.cell(9,1)
    a.text="Aktiviti 1 – Langkah awal"
    for line in ("Demonstrasi.","Aktiviti 2 – Latihan","Latihan terkawal.","Aktiviti 3 – Aplikasi","Ulang dengan selamat."):
        a.add_paragraph(line)
    out=BytesIO();f.save(out)
    return out.getvalue()

class PJHouseStyleTest(unittest.TestCase):
    def test_matches_approved_layout_and_preserves_manual(self):
        raw=fixture()
        teacher={"teacher_class":"1 Cemerlang","reflection_mode":"manual","reflection":"Semakan pertama.\nSemakan kedua."}
        out=Document(BytesIO(word_master(raw,teacher)))
        self.assertEqual([len(t.rows) for t in out.tables],[1,8,3,2])
        self.assertIn("1 Cemerlang",out.tables[0].cell(0,1).text)
        self.assertEqual(out.tables[-1].cell(1,1).text,teacher["reflection"])
        self.assertEqual(out.tables[1].rows[-1].cells[0].text,"Pentaksiran / PBD")
        self.assertEqual(out.tables[1].rows[-1].cells[1].text,"Isi sah: Pengukuhan / PBD")
        self.assertAlmostEqual(out.sections[0].page_width.cm,21,places=2)
    def test_pdf_uses_word_and_keeps_auto_counts_blank(self):
        raw=fixture()
        expected=Document(BytesIO(render(raw,"word",{})))
        self.assertIn("Bilangan murid belum menguasai: ______",expected.tables[-1].cell(1,1).text)
        def converter(master,pages,timeout):
            self.assertEqual(Document(BytesIO(master)).element.xml,expected.element.xml)
            self.assertEqual(pages,1)
            with fitz.open() as d:
                p=d.new_page(width=595.28,height=841.89)
                p.insert_text((25,45),"Maklumat Kelas Pentaksiran / PBD Refleksi")
                return d.tobytes()
        self.assertTrue(render(raw,"pdf",{},converter=converter).startswith(b"%PDF-"))
if __name__=="__main__":
    unittest.main()
