import re
import unittest
from unittest.mock import patch
from docx import Document
from web.moral_m96_t2_activity_pilot import FLAG, apply
from web.moral_rpt_rph_source import load_plan


def fixture():
    d = Document()
    d.add_table(rows=1, cols=2).cell(0, 0).text = "Maklumat subjek"
    d.add_table(rows=1, cols=2).cell(0, 0).text = "Standard"
    t = d.add_table(rows=4, cols=3)
    for i, heading in enumerate(("Fasa", "Set Induksi", "Aktiviti Utama", "Penutup")):
        t.cell(i, 0).text = heading
        t.cell(i, 2).text = "Catatan asal"
    t.cell(2, 1).text = "Aktiviti 1 Asal\nIsi satu.\nAktiviti 2 Asal\nIsi dua."
    d.add_table(rows=1, cols=2).cell(0, 1).text = "Catatan guru kekal."
    return d


def selected(year, n):
    return dict(year=year, lesson=n, subject="MORAL", source="existing-standalone-rph",
                source_variant="moral-rpt-2027", selection=f"m96-{year}-{n:03d}")


class MoralActivityPilotTests(unittest.TestCase):
    def test_default_off(self):
        doc = fixture()
        before = doc.element.xml
        with patch.dict("os.environ", {FLAG:"0"}):
            self.assertFalse(apply(doc, load_plan(2, 1), selected(2, 1)))
        self.assertEqual(before, doc.element.xml)

    @patch.dict("os.environ", {FLAG:"1"})
    def test_four_pins_and_numbered_steps(self):
        for n in (1,2,3,5):
            with self.subTest(session=n):
                doc = fixture()
                unchanged = [doc.tables[k]._tbl.xml for k in (0,1,3)]
                other_rows = [doc.tables[2].rows[k]._tr.xml for k in (0,1,3)]
                self.assertTrue(apply(doc, load_plan(2,n), selected(2,n)))
                body = doc.tables[2].cell(2,1)
                self.assertEqual(re.findall(r"(?m)^Aktiviti (\d):",body.text),["1","2","3"])
                self.assertEqual(re.findall(r"(?m)^([12])\. ",body.text),["1","2"]*3)
                self.assertEqual([r.bold for r in body.paragraphs[0].runs],[True,False,False]*3)
                self.assertEqual(unchanged,[doc.tables[k]._tbl.xml for k in (0,1,3)])
                self.assertEqual(other_rows,[doc.tables[2].rows[k]._tr.xml for k in (0,1,3)])

    @patch.dict("os.environ", {FLAG:"1"})
    def test_outside_cohort_or_mismatched_source_is_identical(self):
        for year,n in ((2,4),(2,6),(2,7),(3,1)):
            doc = fixture()
            before = doc.element.xml
            self.assertFalse(apply(doc,load_plan(year,n),selected(year,n)))
            self.assertEqual(before,doc.element.xml)
        doc=fixture()
        plan=load_plan(2,1)
        self.assertFalse(apply(doc,dict(plan,path=load_plan(2,2)["path"]),selected(2,1)))
        with patch("web.moral_m96_t2_activity_pilot.hashlib.sha1") as hash_object:
            hash_object.return_value.hexdigest.return_value="0"*40
            self.assertFalse(apply(doc,plan,selected(2,1)))

if __name__=="__main__":
    unittest.main()
