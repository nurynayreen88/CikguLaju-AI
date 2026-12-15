import io, os, unittest
from unittest.mock import patch
from docx import Document
from docx.oxml.ns import qn
from web import bm_y3_ordinary_review_pilot_20261207 as y3
from web import bm_y2_ordinary_release_20261206 as y2

class Native:
    def list_bm_themes(self,year):
        return [{"value":"Tema 1: Kekeluargaan","label":"Tema 1: Kekeluargaan"}]
    def list_bm_units(self,year,theme):
        return [{"value":"Unit 1: Keluarga Cergas","label":"Unit 1: Keluarga Cergas"}]
    def list_bm_topics(self,year,theme,unit):
        return [{"value":"Suria Pagi","label":"Suria Pagi"}]

class TestPilot(unittest.TestCase):
    def test_off_means_unchanged(self):
        with patch.dict(os.environ,{y3.FLAG:"0"}):
            self.assertFalse(y3.enabled())
            self.assertEqual(y3.add_themes(Native(),3),Native().list_bm_themes(3))
            self.assertIsNone(y3.new_pdps(Native(),3,"Tema 1: Kekeluargaan","Unit 1: Keluarga Cergas","Suria Pagi"))
            with self.assertRaises(ValueError):y3.word(1,{})
            with self.assertRaises(ValueError):y3.resolve(3,"Unit 1: Keluarga Cergas","bm3rph-001",Native())

    def test_year_separation(self):
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            s=Native()
            self.assertEqual(y3.add_themes(s,2),s.list_bm_themes(2))
            self.assertIsNone(y3.new_pdps(s,2,"Tema 1: Kekeluargaan","Unit 1: Keluarga Cergas","Suria Pagi"))
            with self.assertRaises(ValueError):y2.resolve(3,"Unit 1: Keluarga Cergas","bm3rph-001",s)
            with self.assertRaises(ValueError):y3.resolve(2,"Unit 1: Keluarga Cergas","bm3rph-001",s)

    def test_native_choice_preserved_and_premium_differentiated(self):
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            src=Native();t="Tema 1: Kekeluargaan";u="Unit 1: Keluarga Cergas"
            self.assertEqual(y3.topics(src,3,t,u)[0],src.list_bm_topics(3,t,u)[0])
            self.assertIsNone(y3.new_pdps(src,3,t,u,"Suria Pagi"))
            self.assertEqual(y3.new_pdps(src,3,t,u,y3.TOPIC_PREFIX+"Suria Pagi")[0]["value"],"bm3rph-001")
            self.assertEqual(y3.resolve(3,u,"bm3rph-001",src),1)

    def test_all_28_pkjr_and_other_unapproved_ids_denied(self):
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            self.assertEqual(len(y3.HELD),28)
            for n in set(range(1,166))-set(y3.APPROVED):
                with self.assertRaises(ValueError):
                    y3.word(n,{})
                with self.assertRaises(ValueError):
                    y3.resolve(3,"Unit 1: Keluarga Cergas",f"bm3rph-{n:03}",Native())

    def test_words_keep_teacher_data_and_clean_release_footer(self):
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            for n,r in y3.APPROVED.items():
                d=Document(io.BytesIO(y3.word(n,{"class":"3 Bijak","date":"11/01/2027","students":"27","time":"08:00 - 09:00","reflection":"20 murid mencapai kriteria."})))
                content="\n".join(c.text for table in d.tables for row in table.rows for c in row.cells)
                for value in (r["title"], "3 Bijak","11/01/2027","08:00 - 09:00","20 murid mencapai kriteria.",r["sp"]):
                    self.assertIn(value,content)
                self.assertEqual(d.sections[0].footer.paragraphs[0].text,"")

    def test_shared_year2_layout_signature(self):
        with patch.dict(os.environ,{y3.FLAG:"1","CIKGULAJU_RPH_BLACK_TYPE_ENABLED":"0"}):
            for n in y3.APPROVED:
                doc=Document(io.BytesIO(y3.word(n,{"day":"Isnin"})))
                self.assertEqual([len(t.rows) for t in doc.tables],[1,8,3,2])
                self.assertEqual([[round(c.width.cm,2) for c in t.columns] for t in doc.tables],
                                 [[11.6,6.9],[4.65,13.85],[4.65,13.85],[4.65,13.85]])
                self.assertEqual(doc.styles["Normal"].font.name,"Arial")
                self.assertEqual(doc.styles["Normal"].font.size.pt,9)
                self.assertEqual(doc.paragraphs[0].runs[0].font.size.pt,14)
                for t in doc.tables:
                    self.assertEqual(t._tbl.tblPr.find(qn("w:tblW")).get(qn("w:w")),"10488")
                    self.assertEqual(t.cell(0,0)._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")),"E7EFF7")
                    self.assertTrue(all(edge.get(qn("w:color"))=="A7B5C4" and edge.get(qn("w:sz"))=="4" for edge in t._tbl.tblPr.find(qn("w:tblBorders"))))
                self.assertEqual(doc.tables[1].cell(0,1).paragraphs[0].paragraph_format.space_before.pt,2)
                self.assertIn("Isnin",doc.tables[0].cell(0,1).text)
                activity=[p for p in doc.tables[2].cell(1,1).paragraphs if p.text.startswith("Aktiviti ")]
                self.assertEqual(len(activity),3)
                self.assertTrue(all(p.runs[0].bold for p in activity))

    def test_reviewed_release_class_and_reflection(self):
        with patch.dict(os.environ,{y3.FLAG:"1","CIKGULAJU_RPH_BLACK_TYPE_ENABLED":"1"}):
            for n,r in y3.APPROVED.items():
                d=Document(io.BytesIO(y3.word(n,{})))
                left,right=d.tables[0].rows[0].cells
                self.assertEqual(left.paragraphs[0].text,"Maklumat Subjek")
                self.assertEqual(right.paragraphs[0].text,"Maklumat Kelas")
                self.assertEqual([p.text for p in right.paragraphs[1:]],
                    [label+"\t:" for label in ("Kelas","Tarikh","Hari","Masa","Bil. Murid")])
                self.assertEqual(len({p.paragraph_format.tab_stops[0].position
                                      for p in right.paragraphs[1:]}),1)
                self.assertEqual(d.tables[3].cell(1,1).text.splitlines(),
                    [d.tables[1].cell(3,1).text,"Bilangan murid menguasai:",
                     "Bilangan murid belum menguasai:","Susulan: "+r["rem"]])
                self.assertEqual(d.paragraphs[0].runs[0].font.size.pt,13)

    def test_all_reviewed_items_resolve_and_keep_native_pdp(self):
        class Empty(Native):
            def list_bm_themes(self,year):return []
            def list_bm_units(self,year,theme):return []
            def list_bm_topics(self,year,theme,unit):return []
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            source=Empty();seen=[]
            for theme in y3.add_themes(source,3):
                t=theme["value"]
                for unit in y3.add_units(source,3,t):
                    u=unit["value"]
                    for topic in y3.topics(source,3,t,u):
                        for row in y3.new_pdps(source,3,t,u,topic["value"]):
                            seen.append(y3.resolve(3,u,row["value"],source))
            self.assertEqual(len(seen),137)
            self.assertEqual(set(seen),set(y3.APPROVED))
            self.assertTrue(y3.HELD.isdisjoint(seen))

    def test_iso_date_matches_malay_day_and_print_format(self):
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            d=Document(io.BytesIO(y3.word(18,{"date":"2027-01-12"})))
            actual=d.tables[0].cell(0,1).text
            self.assertIn("12/01/2027",actual)
            self.assertIn("Selasa",actual)
            self.assertNotIn("2027-01-12",actual)

    def test_catalogue_distinguishes_textbook_volumes(self):
        class Empty(Native):
            def list_bm_themes(self,year):return []
            def list_bm_units(self,year,theme):return []
            def list_bm_topics(self,year,theme,unit):return []
        with patch.dict(os.environ,{y3.FLAG:"1"}):
            for n in (1,95):
                x=y3.APPROVED[n]
                rows=y3.new_pdps(Empty(),3,x["theme"],x["unit"],x["title"])
                r=next(z for z in rows if z["pdp_no"]==n)
                self.assertEqual(r["textbook_ref"],f"BT{1 if n<95 else 2} m/s {x['page']}")

    def test_full_ordinary_year_partition_and_source_labels(self):
        self.assertEqual(len(y3.APPROVED),137)
        self.assertTrue(set(y3.APPROVED).isdisjoint(y3.HELD))
        self.assertEqual(set(y3.APPROVED)|set(y3.HELD),set(range(1,166)))
        self.assertEqual(y3.APPROVED[104]["title"],"Bermain Lelayang")
        self.assertIn("tiga daripada empat ayat",y3.APPROVED[68]["objective"])
        for n,p,ba in [(6,None,"BA1 m/s 4"),(54,"43","BA1 m/s 48"),(77,"66","BA1 m/s 72–73")]:
            rec=y3.APPROVED[n]
            self.assertEqual(rec["page"],p)
            self.assertEqual(rec["activitybook_ref"],ba)

if __name__=="__main__":unittest.main()

