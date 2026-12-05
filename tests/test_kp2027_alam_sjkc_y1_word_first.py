"""Source-backed SJKC candidate; no live release."""
import json, unittest, io
from pathlib import Path
from docx import Document
from tools.build_kp2027_alam_sjkc_y1 import inventory, rph_word, default_reflection

ROOT=Path(__file__).resolve().parents[1]
AUDIT=ROOT/"audits"

class AlamSJKCQA(unittest.TestCase):
    def test_source_sequence_and_page_map(self):
        rows=inventory()
        prior=json.loads((AUDIT/"kp2027_alam_t1_rpt93_source64_83sp_qa29_20261122.json").read_text())["mappings"]
        self.assertEqual([(r["number"],r["standards"][0]["code"]) for r in rows],
                         [(r["rpt_pdp"],r["sp"]) for r in prior])
        source={}
        for tag in ("theme1","theme2_6"):
            d=json.loads((AUDIT/f"kp2027_alam_sjkc_y1_{tag}_dk_bt_mapping_20261205.json").read_text())
            for m in d["mapping"]:source[m["sp"]]=m
        self.assertEqual(len(source),83)
        for r in rows:
            m=source[r["standards"][0]["code"]]
            self.assertEqual(r["dk_print_page"],m["dk_print_page"])
            self.assertEqual([int(x) for x in r["textbook_pages"].split(",")],m["bt_print_pages"])
            self.assertEqual(r["evidence_status"],m["evidence_status"])
            self.assertEqual(r["status"],"QA_HOLD")
    def test_header_and_reflection(self):
        for r in inventory():
            file=io.BytesIO()
            rph_word(r,file,{"Kelas":"1 Amanah","Tarikh":"5 Disember","Masa":"8:00","Bil. Murid":"25"})
            file.seek(0); d=Document(file); t=d.tables[0]
            self.assertIn("Kelas: 1 Amanah",t.cell(0,0).text)
            self.assertIn("Alam dan Manusia SJKC",t.cell(0,1).text)
            self.assertIn(r["title"],t.cell(0,1).text)
            self.assertIn(default_reflection(r),t.rows[-1].cells[1].text)
            self.assertEqual(t.rows[-1].cells[0].text,"Refleksi")
        file=io.BytesIO()
        rph_word(inventory()[0],file,{"Refleksi":"Refleksi manual guru."})
        file.seek(0)
        self.assertEqual(Document(file).tables[0].rows[-1].cells[1].text,"Refleksi manual guru.")
    def test_adapter_inventory_and_invalid_request(self):
        from web import kp2027_alam_sjkc_y1 as a
        self.assertEqual(a.CODE,"alam_sjkc")
        self.assertEqual(len(a.public_items(a.inventory())),93)
        for n in (0,94,"1",True):
            with self.assertRaises(ValueError):
                a.render_pair(n,{})

if __name__=="__main__": unittest.main()

