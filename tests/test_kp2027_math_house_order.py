from io import BytesIO
import unittest
from unittest.mock import patch

import fitz
from docx import Document
from web.kp2027_math_house_order import _FIELDS, _HEAD, _split, render


def fixture(supplement=False):
    d=Document()
    d.add_paragraph("RANCANGAN PENGAJARAN HARIAN")
    if supplement:
        head=d.add_table(rows=1,cols=2)
        t=d.add_table(rows=14,cols=2)
        rows=t.rows
        left,right=head.rows[0].cells
    else:
        t=d.add_table(rows=15,cols=3)
        left=t.cell(0,0).merge(t.cell(0,1));right=t.cell(0,2)
        rows=t.rows[1:]
    left.text=_HEAD
    for field in ("Tahun 1", "Tajuk: Kenal Nombor", "Kandungan: Nombor Bulat"):
        left.add_paragraph(field)
    right.text="Maklumat PdP"
    for label in ("Kelas:", "Tarikh:", "Masa:", "Bil. Murid:"):
        right.add_paragraph(label)
    for r,label in zip(rows,_FIELDS,strict=True):
        r.cells[0].text=label
        c=r.cells[1] if supplement else r.cells[1].merge(r.cells[2])
        c.text="Murid menyatakan dua maklumat dengan tepat." if label=="Kriteria Kejayaan" else "Isi PdP kekal."
    out=BytesIO();d.save(out)
    return out.getvalue()


class HouseMathTests(unittest.TestCase):
    def test_existing_base_shape(self):
        for supplement in [False]:
            with self.subTest(supplement=supplement):
                raw=fixture(supplement)
                initial=Document(BytesIO(raw))
                split=Document(BytesIO(_split(raw)))
                self.assertEqual(initial.element.xpath(".//w:t/text()"), split.element.xpath(".//w:t/text()"))
                self.assertEqual([len(t.rows) for t in split.tables], [1,7,4,3])
                teacher={"teacher_class":"1 Cemerlang","teacher_date":"2027-01-04",
                         "teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25",
                         "reflection_mode":"manual","reflection":"Ulang semula secara berpandu."}
                word=render(raw,"word",teacher,converter=lambda *_a,**_k:self.fail("Word must not contact converter"))
                d=Document(BytesIO(word))
                self.assertIn("1 Cemerlang",d.tables[0].cell(0,1).text)
                self.assertIn("Hari\t: Isnin",d.tables[0].cell(0,1).text)
                self.assertEqual(d.tables[-1].rows[-1].cells[1].text,"Ulang semula secara berpandu.")
                def converter(w,n,timeout):
                    self.assertEqual(Document(BytesIO(w)).element.xml,d.element.xml)
                    self.assertEqual(n,1)
                    p=fitz.open()
                    page=p.new_page(width=595.28,height=841.89)
                    page.insert_text((40,80),"Kriteria Kejayaan, Set Induksi, Refleksi")
                    out=p.tobytes();p.close()
                    return out
                self.assertTrue(render(raw,"pdf",teacher,converter=converter).startswith(b"%PDF-"))

    def test_blank_header_and_objective_linked_reflection(self):
        with patch.dict("os.environ", {"CIKGULAJU_RPH_TITLE_TABLE_KP2027_MATH_SK":"1"}):
            d=Document(BytesIO(render(fixture(),"word",{})))
        left,right=d.tables[0].rows[0].cells
        self.assertEqual(left.paragraphs[1].text,"Subjek\t: Matematik")
        self.assertEqual([p.text for p in right.paragraphs],
                         ["Maklumat Kelas","Kelas\t:","Tarikh\t:","Hari\t:","Masa\t:","Bil. Murid\t:"])
        self.assertEqual(len({p.paragraph_format.tab_stops[0].position for p in right.paragraphs[1:]}),1)
        self.assertEqual(d.tables[-1].rows[-1].cells[-1].text.splitlines(),
                         ["Murid menyatakan dua maklumat dengan tepat.","Bilangan murid menguasai:",
                          "Bilangan murid belum menguasai:","Susulan: Isi PdP kekal."])

    def test_unknown_template_stops(self):
        out=BytesIO();Document().save(out)
        with self.assertRaises(ValueError):
            _split(out.getvalue())

    def test_noncanonical_supplement_rejected(self):
        with self.assertRaises(ValueError):
            _split(fixture(True))

if __name__ == '__main__':
    unittest.main()

