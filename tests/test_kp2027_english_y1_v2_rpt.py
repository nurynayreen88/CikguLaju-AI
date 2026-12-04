import csv
import hashlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from web import kp2027_english_y1_v2_rpt as rpt

ROOT = Path(__file__).resolve().parents[1]

class EnglishV2RptTest(unittest.TestCase):
    def fixture(self):
        doc=Document()
        doc.add_paragraph("SCHOOL NAME")
        doc.add_paragraph("________________")
        doc.add_paragraph("TEACHER NAME")
        doc.add_paragraph("________________")
        doc.add_table(1,1).cell(0,0).text="SCHOOL CREST"
        rows=[]
        inventory={}
        n=0
        for unit,count in rpt.UNIT_COUNTS.items():
            for _ in range(count):
                n+=1
                row=dict(lesson=n,unit=unit,unit_name=f"Topic {unit}",book="1",
                         cs="1.1",ls="1.1.1",title=f"Lesson title {n}",
                         source_focus=f"Different book focus {n}",skill="Listening")
                rows.append(row)
                inventory[n]=dict(unit=unit,unit_name=row["unit_name"],
                    content_standard=row["cs"],learning_standard=row["ls"],title=row["title"])
        for start in range(0,150,12):
            table=doc.add_table(1,6)
            table.rows[0].cells[0].text="Week"
            for row in rows[start:start+12]:
                c=table.add_row().cells
                c[0].text=str((row["lesson"]-1)//4+1)
                c[1].text=f'{row["lesson"]:03d}'
                c[2].text=f'Unit {row["unit"]}: {row["unit_name"]} — {row["source_focus"]} ({row["skill"]})'
                c[3].text="1.1 Full content standard\n1.1.1 Full learning standard"
                c[4].text="Activities and assessment preserved"
                c[5].text="p. 1"
        original=io.BytesIO();doc.save(original)
        mapping=io.StringIO()
        writer=csv.DictWriter(mapping,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
        raw=io.BytesIO()
        with ZipFile(raw,"w") as z:
            z.writestr("RPT_BI_KP2027_V2_QA.docx",original.getvalue())
            z.writestr("lesson_mapping_QA.csv",mapping.getvalue())
            z.writestr("qa_summary.json",json.dumps(dict(lesson_count=150,active_standards=24,printed_page_coverage=111)))
        return raw.getvalue(),inventory

    def test_repair_preserves_all_150_and_cover(self):
        raw,items=self.fixture()
        with patch.multiple(rpt.source,ARCHIVE_BYTES=len(raw),DIGEST=hashlib.sha256(raw).hexdigest()):
            result=rpt.repair_word(raw,items,{"school":"SK Contoh","teacher":"Guru Contoh"})
            doc=Document(io.BytesIO(result))
            lessons=[]
            for t in doc.tables[1:]:
                for row in t.rows[1:]:
                    c=row.cells;n=int(c[1].text);lessons.append(n)
                    self.assertIn(items[n]["title"],c[2].text)
                    self.assertNotIn("Different book focus",c[2].text)
                    self.assertEqual(c[3].text,"1.1 Full content standard\n1.1.1 Full learning standard")
                    self.assertEqual(c[4].text,"Activities and assessment preserved")
                    self.assertEqual(c[5].text,"p. 1")
            self.assertEqual(lessons,list(range(1,151)))
            self.assertEqual([p.text for p in doc.paragraphs].count("Guru Contoh"),1)
            self.assertEqual([p.text for p in doc.paragraphs].count("SK Contoh"),1)
            items[1]["title"]="wrong title"
            with self.assertRaises(ValueError):rpt.repair_word(raw,items)
    def test_pdf_lesson_extraction_and_negative_controls(self):
        import fitz
        raw,items=self.fixture()
        with patch.multiple(rpt.source,ARCHIVE_BYTES=len(raw),DIGEST=hashlib.sha256(raw).hexdigest()):
            word=rpt.repair_word(raw,items)
        doc=Document(io.BytesIO(word))
        # Built-in PDF Helvetica does not encode em dashes consistently.
        # Use ASCII in this isolated extraction fixture; actual production
        # conversion must still validate the original Unicode title.
        for table in doc.tables[1:]:
            for row in table.rows[1:]:
                p=row.cells[2].paragraphs[0]
                for run in p.runs:
                    run.text=run.text.replace("—","-")
        word_buffer=io.BytesIO()
        doc.save(word_buffer)
        word=word_buffer.getvalue()
        rows=[row.cells for table in doc.tables[1:] for row in table.rows[1:]]
        def pdf_fixture(omit=None,swap=False,bad_title=None):
            with fitz.open() as pdf:
                for page_no in range(16):
                    page=pdf.new_page(width=841.89,height=595.28)
                    page.insert_text((35,30),"Synthetic QA page")
                    if page_no not in range(1,14):
                        continue
                    for j,cells in enumerate(rows[(page_no-1)*12:page_no*12]):
                        n=int(cells[1].text)
                        if n==omit:
                            continue
                        display=3-n if swap and n in (1,2) else n
                        page.insert_text((40,60+j*40),f"{display:03d}",fontsize=9)
                        title=cells[2].text if n!=bad_title else "Wrong title"
                        page.insert_text((100,60+j*40),title,fontsize=9)
                return pdf.tobytes()
        rpt.verify_pdf(pdf_fixture(),word)
        for broken in (pdf_fixture(omit=73),pdf_fixture(swap=True),pdf_fixture(bad_title=82)):
            with self.assertRaises(rpt.PdfQAError):
                rpt.verify_pdf(broken,word)

    def test_separate_default_closed_gate(self):
        self.assertNotEqual(rpt.FLAG,rpt.source.FLAG)
        s=(ROOT/"web/rpt_2027_all_http.py").read_text()
        self.assertIn('os.environ.get(english_v2_rpt.FLAG)=="1"',s)
        self.assertIn('os.environ.get(english_v2_rpt.FLAG)!="1"',s)
        self.assertIn('fmt=="docx" and not paid_cover',s)
        page=(ROOT/"web_v1_static_preview/index.html").read_text()
        self.assertIn('"english","english_v2"',page)
        self.assertIn('if(entry.item.code==="english_v2")',page)

if __name__=="__main__":unittest.main()
