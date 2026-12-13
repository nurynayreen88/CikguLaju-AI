import unittest
from unittest.mock import patch
from web import kssr_rbt_t4_reviewed as rbt

class ReviewedRBT(unittest.TestCase):
    def test_exact_scope_and_catalogue(self):
        with patch.object(rbt,"_rows",return_value=[{}]*8):
            self.assertTrue(rbt.ready(4))
            self.assertTrue(rbt.ready(5))
            self.assertTrue(rbt.ready(6))
            self.assertFalse(rbt.ready(3))
        items=[x for u in rbt.choices() for x in rbt.choices(u["value"])]
        self.assertEqual(len(items),32)
        self.assertEqual(len({x["value"] for x in items}),32)
        with self.assertRaises(rbt.NativeRPHUnavailable):
            rbt.selection("u99","001")

    def test_draft_or_error_keeps_legacy(self):
        with patch.object(rbt,"_rows",side_effect=lambda year:[{}]*8 if year==4 else []):
            self.assertTrue(rbt.ready(4))
            self.assertFalse(rbt.ready(5))
            self.assertFalse(rbt.ready(6))
        with patch.object(rbt,"_rows",side_effect=ValueError("mismatched pin")):
            self.assertFalse(rbt.ready(4))

    def test_wrong_subject_is_rejected_before_storage(self):
        with patch.object(rbt,"_rows") as rows:
            with self.assertRaises(rbt.NativeRPHUnavailable):
                rbt.document({"year":4,"subject":"MUZIK","source":rbt.SOURCE},"word")
            rows.assert_not_called()

    def test_word_personalization_preserves_only_reserved_fields(self):
        from io import BytesIO
        from zipfile import ZipFile
        from docx import Document
        doc = Document()
        header = doc.add_table(rows=1, cols=2)
        header.cell(0, 0).text = "Reka Bentuk dan Teknologi"
        panel = header.cell(0, 1)
        panel.text = "Maklumat Kelas"
        for label in ("Kelas","Tarikh","Hari","Masa","Bil. Murid"):
            panel.add_paragraph(label+": ___")
        lesson = doc.add_table(rows=1, cols=2)
        lesson.cell(0, 0).text = "Aktiviti 1"
        lesson.cell(0, 1).text = "Kenal pasti tiga simbol keselamatan."
        reflect = doc.add_table(rows=1, cols=2)
        reflect.cell(0, 0).text = "Refleksi"
        reflect.cell(0, 1).text = "_____ murid menguasai."
        reflect.cell(0, 1).add_paragraph("_____ murid belum menguasai.")
        stream = BytesIO()
        doc.save(stream)
        raw = stream.getvalue()
        fields = {"class":"","date":"","time":"","students":"","reflection":""}
        self.assertIs(rbt.personalize(raw, fields), raw)
        change = rbt.personalize(raw, {"class":"4 A & B","date":"2027-02-03","time":"8.00–9.00","students":"26","reflection":"25 murid menguasai.\nSeorang dibimbing."})
        with ZipFile(BytesIO(raw)) as old, ZipFile(BytesIO(change)) as new:
            self.assertEqual(old.namelist(),new.namelist())
            for name in old.namelist():
                if name!="word/document.xml":
                    self.assertEqual(old.read(name),new.read(name))
        result=Document(BytesIO(change))
        self.assertEqual([p.text for p in result.tables[0].cell(0,1).paragraphs], [
            "Maklumat Kelas","Kelas: 4 A & B","Tarikh: 2027-02-03","Hari: Rabu",
            "Masa: 8.00–9.00","Bil. Murid: 26"])
        self.assertEqual(result.tables[1].cell(0,1).text,"Kenal pasti tiga simbol keselamatan.")
        self.assertEqual(result.tables[-1].cell(0,1).text,"25 murid menguasai.\nSeorang dibimbing.")
        changed_header = doc.tables[0].cell(0,1)
        changed_header.paragraphs[0].text = "Kotak tidak dikenali"
        stream = BytesIO()
        doc.save(stream)
        with self.assertRaises(ValueError):
            rbt.personalize(stream.getvalue(), {**fields,"class":"4 A"})
