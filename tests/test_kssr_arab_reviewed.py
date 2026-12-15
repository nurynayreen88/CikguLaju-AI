from hashlib import sha256
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from web import kssr_arab_reviewed as release

class ArabicPrivateTests(unittest.TestCase):
    cfg={"account_backend":"supabase"}
    reviewer={"authenticated":True,"telegram_user_id":12}
    other={"authenticated":True,"telegram_user_id":17}

    def test_catalogue_identity(self):
        for year,total in ((2,60),(3,60),(4,58),(5,60),(6,60)):
            units=release.choices(year)
            self.assertEqual(len(units),4)
            self.assertEqual(sum(len(release.choices(year,r["value"])) for r in units),total)
            with self.assertRaises(release.NativeRPHUnavailable):
                release.selection(year,"u04","001")
            with self.assertRaises(ValueError):
                release.choices(year,"../u01")

    def test_controls_fail_closed(self):
        with patch.object(release,"_server_settings",return_value=("https://storage.test","fake")):
            with patch.object(release,"_control",return_value=("preview",12)):
                self.assertTrue(release.ready(4,self.reviewer,True,self.cfg))
                self.assertFalse(release.ready(4,self.reviewer,False,self.cfg))
                self.assertFalse(release.ready(4,self.other,True,self.cfg))
                self.assertFalse(release.ready(4,{"telegram_user_id":12},True,self.cfg))
                self.assertTrue(release.ready(3,self.reviewer,True,self.cfg))
                self.assertFalse(release.ready(3,self.other,True,self.cfg))
                self.assertFalse(release.ready(3,self.reviewer,False,self.cfg))
                with patch.dict(os.environ, {"CIKGULAJU_ARAB_SK_Y3_PRIVATE_READY":"0"}):
                    self.assertFalse(release.ready(3,self.reviewer,True,self.cfg))
            with patch.object(release,"_control",return_value=None):
                self.assertFalse(release.ready(4,self.reviewer,True,self.cfg))
                self.assertFalse(release.ready(2,self.reviewer,True,self.cfg))
            with patch.object(release,"_control",return_value=("live",None)):
                self.assertTrue(release.ready(5,self.other,False,self.cfg))
                with patch.dict(os.environ,{"CIKGULAJU_ARAB_SK_Y5_PRIVATE_READY":"0"}):
                    self.assertFalse(release.ready(5,self.reviewer,True,self.cfg))

    def test_exact_asset_and_scoped_menu(self):
        data=b"PK\x03\x04example"
        pin={"bytes":len(data),"sha256":sha256(data).hexdigest()}
        self.assertEqual(release._matched(data,pin,b"PK"),data)
        with self.assertRaises(ValueError):
            release._matched(b"PK"+data[2:-1]+b"z",pin,b"PK")
        root=Path(__file__).resolve().parents[1]
        self.assertIn('if subject == "ARAB":',(root/"web/unified_rph_web.py").read_text())
        self.assertIn(release.SOURCE,(root/"web_v1_static_preview/index.html").read_text())
        self.assertIn('arabic.ready(year, account, _has_paid_access(account), config)',(root/"tools/run_web_v1_preview.py").read_text())

    def test_word_header_and_reflection(self):
        from io import BytesIO
        from docx import Document

        source = Document()
        left, right = source.add_table(rows=1, cols=2).rows[0].cells
        for cell, lines in ((left, ("المادة: اللغة العربية", "الصف: ٤",
                                     "المحور: المدرسة", "الموضوع: القراءة")),
                            (right, ("بيانات الصف", *release._LABELS))):
            cell.paragraphs[0].text = lines[0]
            for line in lines[1:]:
                cell.add_paragraph(line)
        for cell in (left, right):
            for p in cell.paragraphs:
                p.paragraph_format.right_indent = 0
        skill, goal = source.add_table(rows=1, cols=2).rows[0].cells
        skill.text, goal.text = "معيار النجاح", "يقرأ التلميذ أربع كلمات صحيحة."
        source.add_table(rows=1, cols=2).cell(0, 1).text = "النشاط محفوظ"
        label, note = source.add_table(rows=1, cols=2).rows[0].cells
        label.text = "التأمل"
        note.text = "النموذج القديم"
        note.add_paragraph("السطر الثاني")
        data = BytesIO()
        source.save(data)
        blank = {"class": "", "date": "", "time": "", "students": ""}
        for fields in (blank, {"class": "4 Amanah", "date": "2027-01-04",
                               "time": "08:00", "students": "29"}):
            doc = Document(BytesIO(release._fill(data.getvalue(), fields)))
            subject, klass = doc.tables[0].rows[0].cells
            self.assertIn("المحور\t:\tالمدرسة", subject.text)
            if fields["date"]:
                self.assertIn("اليوم\t:\tالاثنين", klass.text)
                self.assertIn("عدد التلاميذ\t:\t٢٩", klass.text)
            else:
                self.assertTrue(all(p.text.endswith(":") for p in klass.paragraphs[1:]))
            body = doc.tables[3].cell(0, 1).text.splitlines()
            self.assertEqual(body[0], "يقرأ التلميذ أربع كلمات صحيحة.")
            self.assertTrue(body[1].startswith("عدد التلاميذ الذين حقّقوا المعيار:"))
            self.assertTrue(body[2].startswith("عدد التلاميذ الذين لم يحقّقوا المعيار:"))
            self.assertEqual(doc.tables[2].cell(0, 1).text, "النشاط محفوظ")
        manual = "ملاحظة جديدة\nمتابعة خاصة"
        doc = Document(BytesIO(release._fill(data.getvalue(), {**blank, "reflection": manual})))
        self.assertEqual(doc.tables[3].cell(0, 1).text, manual)
