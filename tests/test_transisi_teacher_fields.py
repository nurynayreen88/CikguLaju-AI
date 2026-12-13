from io import BytesIO
from pathlib import Path
import unittest

from docx import Document
from docx.shared import Pt

from web import transisi_teacher_fields as m

PAYLOAD = dict(class_name="1 Ujian", date="2027-01-05", start="08:30", end="09:00", students="24")


def make_master():
    d=Document()
    t=d.add_table(rows=2, cols=2)
    t.cell(0,0).text="Maklumat kelas"
    p=t.cell(1,0).paragraphs[0]
    p.add_run("Kelas: __________   Tarikh: __________").font.size=Pt(9.5)
    p.add_run().add_break()
    p.add_run("Masa: __________   Bil. murid: ______").font.size=Pt(9.5)
    d.add_paragraph("Rancangan Pengajaran Harian")
    out=BytesIO()
    d.save(out)
    return out.getvalue()


class TeacherFields(unittest.TestCase):
    def test_preserves_original(self):
        source=make_master()
        fields=m.validate(PAYLOAD)
        word=m.word(source,fields)
        cell=Document(BytesIO(word)).tables[0].cell(1,0)
        self.assertEqual(cell.text,"Kelas: 1 Ujian   Tarikh: 05/01/2027\nMasa: 08:30 - 09:00   Bil. murid: 24")
        self.assertEqual(cell.paragraphs[0].runs[0].font.size,Pt(9.5))
        self.assertIn("__________",Document(BytesIO(source)).tables[0].cell(1,0).text)

    def test_keeps_unsupplied_values_blank(self):
        source=make_master()
        cell=Document(BytesIO(m.word(source,m.validate(dict.fromkeys(m.KEYS,"")|{"class_name":"1 Ujian"})))).tables[0].cell(1,0)
        self.assertEqual(cell.text,"Kelas: 1 Ujian   Tarikh: __________\nMasa: __________   Bil. murid: ______")

    def test_rejects_invalid_and_extra(self):
        for key,v in (("class_name","<script>"),("date","2027-02-30"),("start","11:00"),("end",""),("students","400"),("students","0"),("extra","t")):
            with self.subTest(key=key,value=v),self.assertRaises(ValueError):
                m.validate(PAYLOAD|{key:v})

    def test_accepts_standalone_house_labels_in_metadata_cell(self):
        d=Document()
        t=d.add_table(rows=1, cols=2)
        header=t.cell(0,1)
        header.text="Maklumat Kelas"
        for key in ("Kelas:", "Tarikh:", "Masa:", "Bilangan Murid:"):
            header.add_paragraph(key)
        stream=BytesIO(); d.save(stream)
        out=Document(BytesIO(m.word(stream.getvalue(), m.validate(PAYLOAD))))
        self.assertEqual(out.tables[0].cell(0,1).text,
            "Maklumat Kelas\nKelas: 1 Ujian\nTarikh: 05/01/2027\nMasa: 08:30 - 09:00\nBilangan Murid: 24")

    def test_unknown_template_not_changed_silently(self):
        d=Document();d.add_paragraph("Other")
        stream=BytesIO();d.save(stream)
        with self.assertRaises(ValueError):
            m.word(stream.getvalue(), m.validate(PAYLOAD))


if __name__=="__main__":
    unittest.main()
