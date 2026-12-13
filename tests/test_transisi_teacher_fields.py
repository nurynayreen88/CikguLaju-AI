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


    def test_aligned_header_values_and_empty_fields(self):
        d=Document()
        t=d.add_table(rows=1,cols=2)
        left,right=t.rows[0].cells
        left.text="Subjek\t: Alam dan Manusia"
        for value in ("Tahun\t: 1 SK","Tajuk\t: Kelas Saya","Minggu 1","Modul murid\t: 13"):
            left.add_paragraph(value)
        right.text="Maklumat Kelas"
        for label in ("Kelas","Tarikh","Masa","Bil. Murid"):
            p=right.add_paragraph(label+"\t:")
            p.paragraph_format.tab_stops.add_tab_stop(Pt(58))
        d.add_paragraph("Ayat dan susunan aktiviti tidak boleh berubah.")
        stream=BytesIO();d.save(stream)
        raw=stream.getvalue()
        blank=m.validate(dict.fromkeys(m.KEYS,""))
        self.assertIs(m.word(raw,blank),raw)
        out=Document(BytesIO(m.word(raw,blank|{"Kelas:":"1 Ujian"})))
        panel=out.tables[0].rows[0].cells[-1]
        self.assertEqual([p.text for p in panel.paragraphs],
                         ["Maklumat Kelas","Kelas\t: 1 Ujian","Tarikh\t:","Masa\t:","Bil. Murid\t:"])
        for p in panel.paragraphs[1:]:
            self.assertEqual(p.paragraph_format.tab_stops[0].position,Pt(58))
        self.assertEqual(out.paragraphs[-1].text,d.paragraphs[-1].text)


    def test_aligned_release_only_activates_exact_manifest_marker(self):
        from unittest.mock import patch
        from web import transisi_house_release as release, transisi_sk_133 as route
        import json
        self.addCleanup(release.active.cache_clear)
        v2=release.pins("house-v2")
        v3=release.pins("house-v3")
        with patch.object(route,"_read",return_value=json.dumps(v2).encode()):
            release.active.cache_clear()
            self.assertEqual(release.item("web"),v2["web"])
        with patch.object(route,"_read",return_value=json.dumps(v3).encode()):
            release.active.cache_clear()
            self.assertEqual(release.item("checkout"),v3["checkout"])
        with patch.object(route,"_read",return_value=b'{}'):
            release.active.cache_clear()
            self.assertIsNone(release.item("web"))


if __name__=="__main__":
    unittest.main()
