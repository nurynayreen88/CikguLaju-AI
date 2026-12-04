import io
import unittest
from unittest.mock import patch

from docx import Document
from web import kp2027_english_sjk_y1_compact as sjk

class CompactSjkTest(unittest.TestCase):
    def test_complete_overlay(self):
        rows=sjk.activities()
        self.assertEqual(list(rows),list(range(1,151)))
        self.assertTrue(all(len(r["model"])<=180 for r in rows.values()))
        self.assertEqual(len({r["model"] for r in rows.values()}),150)

    @staticmethod
    def set_paragraphs(cell, value):
        for i,line in enumerate(value.splitlines()):
            p=cell.paragraphs[0] if i==0 else cell.add_paragraph()
            p.add_run(line)

    def sample(self):
        doc=Document()
        doc.add_paragraph("Daily Lesson Plan")
        h=doc.add_table(1,2)
        self.set_paragraphs(h.cell(0,0),"Subject\tEnglish\nYear\tYear 1\nTopic\tUnit 1: Hello, Friends! — Hello and good morning")
        self.set_paragraphs(h.cell(0,1),"Class\t1 A\nDate\t04/01/2027\nTime\t08:00\nNumber of Pupils\t25")
        t=doc.add_table(9,2)
        labels=["Content Standard","Learning Standard","Learning Objectives","Success Criteria",
                "Prior Knowledge","Teaching and Learning Materials","Cross-Curricular Elements / Values",
                "HOTS / 21st Century Learning","Assessment"]
        values=["2.2 Engage in conversation and informal discussion",
                "2.2.1 Understand and use basic, formulaic expressions to greet, express thanks, apologise and take leave.",
                "By the end of the lesson, pupils can use two greetings and one farewell.",
                "Use two greetings and one farewell. Teacher records achievement.",
                "Familiar greetings","Bright Minds Student Book p. 1; cards",
                "Respect","Pair practice","Observe individual task evidence."]
        for i,(label,val) in enumerate(zip(labels,values)):
            t.cell(i,0).text=label
            t.cell(i,1).text=val
        p=doc.add_table(4,3)
        for n,(label,val) in enumerate([("Phase","Teaching and Learning Activities"),("Set Induction","1. Introduce the topic.\n2. Explain."),("Main Activities","Activity 1 — Explore\n1. Model.\n2. Practise.\nActivity 2 — Textbook task\n1. Listen.\n2. Correct.\nActivity 3 — Assessment\n1. Respond."),("Closure","1. Share.\n2. Review.")]):
            p.cell(n,0).text=label
            self.set_paragraphs(p.cell(n,1),val)
        ref=doc.add_table(2,2)
        ref.cell(0,0).text="Remedial / Enrichment"
        ref.cell(0,1).text="Remedial: phrase frame.\nEnrichment: new prompt."
        ref.cell(1,0).text="Reflection"
        ref.cell(1,1).text="Manual reflection."
        b=io.BytesIO()
        doc.save(b)
        return b.getvalue()

    def test_compact_retains_standards_materials_and_teacher(self):
        original=self.sample()
        row={"lesson":1,"title":"Hello and good morning","learning_standard":"2.2.1"}
        with patch.object(sjk.source,"personalize",return_value=(original,[])):
            word,expected=sjk.compact_word(original,row)
        d=Document(io.BytesIO(word))
        old=Document(io.BytesIO(original))
        self.assertEqual(d.tables[0].cell(0,0).paragraphs[0].text,"Subject\tEnglish SJK")
        self.assertEqual(d.tables[0].cell(0,1).text,old.tables[0].cell(0,1).text)
        for i in (0,1,2,5):
            self.assertEqual(d.tables[1].cell(i,1).text,old.tables[1].cell(i,1).text)
        self.assertEqual(d.tables[-1].cell(1,1).text,"Manual reflection.")
        main=d.tables[2].cell(2,1).paragraphs
        self.assertEqual(len(main),9)
        for i in (0,3,6):
            self.assertTrue(main[i].runs[0].bold)
            self.assertTrue(main[i+1].text.startswith("1. "))
            self.assertTrue(main[i+2].text.startswith("2. "))
            self.assertGreater(len(main[i+2].text.split()),12)
        self.assertIn(sjk.activities()[1]["criterion"],expected)
        self.assertNotIn("V2",d.tables[0].cell(0,0).text)


    def test_rpt_all_150_match_compact_tasks_and_keep_source_fields(self):
        doc=Document()
        for text in ("ENGLISH  •  YEAR 1",
                     "KURIKULUM PERSEKOLAHAN 2027  |  V2 (Text Book Based)",
                     "English SK  •  Year 1  •  2027",
                     "ANNUAL TEACHING PLAN — ENGLISH YEAR 1",
                     "One common lesson sequence for SK. Old timing.",
                     "Term breaks (2027 V1 reference; subject to official calendar).",
                     "Dates and actual lesson allocation must be confirmed.",
                     "Ministry of Education Malaysia. Dokumen Kurikulum Bahasa Inggeris SK Tahun 1.",
                     "CikguLaju English SK Year 1 RPT V1 (150 lessons).",
                     "The SJK curriculum and allocation must be confirmed independently."):
            doc.add_paragraph(text)
        doc.sections[0].header.paragraphs[0].text="ANNUAL TEACHING PLAN  •  ENGLISH YEAR 1  •  KP2027"
        doc.add_table(1,1).cell(0,0).text="SCHOOL CREST"
        for start in range(1,151,12):
            t=doc.add_table(1,6)
            for n in range(start,min(start+12,151)):
                c=t.add_row().cells
                for i,value in enumerate((str((n-1)//4+1),f"{n:03d}",f"Unit / topic {n}","Original full CS / LS","Old task",f"p. {n}")):
                    c[i].text=value
                c[4].add_paragraph("Evidence: original.")
        buf=io.BytesIO()
        doc.save(buf)
        with patch.object(sjk.rpt_source,"repair_word",return_value=buf.getvalue()):
            word=sjk.rpt_word(b"",{})
        result=Document(io.BytesIO(word))
        body="\n".join(p.text for p in result.paragraphs)
        self.assertNotIn("V2",body)
        self.assertNotIn("V1",body)
        self.assertIn("978-967-420-800-4",body)
        self.assertIn("ENGLISH SJK",body)
        self.assertIn("ENGLISH SJK",result.sections[0].header.paragraphs[0].text)
        seen=[]
        for t in result.tables[1:]:
            for row in t.rows[1:]:
                c=row.cells
                n=int(c[1].text)
                seen.append(n)
                a=sjk.activities()[n]
                self.assertEqual(c[2].text,f"Unit / topic {n}")
                self.assertEqual(c[3].text,"Original full CS / LS")
                self.assertEqual(c[5].text,f"p. {n}")
                self.assertEqual(c[4].paragraphs[0].text,a["guided"]+" "+a["application"])
                self.assertEqual(c[4].paragraphs[1].text,"Evidence: "+a["criterion"])
        self.assertEqual(seen,list(range(1,151)))

    def test_independent_release_switches_and_protected_routes(self):
        import os
        from flask import Flask
        from web.kp2027_english_y1_rph_web import create_blueprint
        app=Flask(__name__)
        app.register_blueprint(create_blueprint(sjk=True))
        client=app.test_client()
        base="/api/kp2027/sjk/tahun-1/bahasa-inggeris-sjk"
        with patch.dict(os.environ,{sjk.FLAG:"0",sjk.source.FLAG:"1"}):
            self.assertEqual(client.get(base+"/available").status_code,503)
            self.assertEqual(client.post(base+"/download").status_code,503)
        with patch.dict(os.environ,{sjk.FLAG:"1",sjk.source.FLAG:"0"}):
            self.assertEqual(client.post(base+"/download",json={"lesson":1,"format":"word"}).status_code,403)
        self.assertNotEqual(sjk.FLAG,sjk.source.FLAG)
        self.assertNotEqual(sjk.RPT_FLAG,sjk.rpt_source.FLAG)

    def test_pdf_compound_wrap_is_not_a_content_loss(self):
        self.assertEqual(sjk.pdf_layout_text("Read four teacher-\nprovided words from cards."),
                         "Read four teacher-provided words from cards.")
        self.assertEqual(sjk.pdf_layout_text("teacher-\nprovided"), "teacher-provided")
        self.assertNotEqual(sjk.pdf_layout_text("Read four words from cards."),
                            "Read four teacher-provided words from cards.")

    def test_unknown_lesson_rejected(self):
        with self.assertRaises(ValueError):
            sjk.rph_word(b"",{},151)

if __name__=="__main__":
    unittest.main()
