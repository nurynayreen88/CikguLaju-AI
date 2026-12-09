import os
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

import fitz
from test_science_5p_candidate_web import CandidateTest
from web import science_5p_candidate_web as route
from web import science_5p_published_word_master as master

def pdf(width=595.276, height=841.89, pages=1):
    with fitz.open() as d:
        for _ in range(pages):
            p=d.new_page(width=width,height=height)
            p.insert_text((55,75),"Synthetic route fixture")
        return d.tobytes()

class TestPublishedMaster(CandidateTest):
    def test_master_pdf_same_word_and_charge_after_success(self):
        self.login()
        url="/api/kssr/sk/science/5p/download"
        h={"Origin":route.ORIGIN}
        with patch.dict(os.environ,{master.FLAG:"1","CIKGULAJU_RPH_SUBJECT_PALETTE":"1"}):
            word=self.client.post(url,json=self.payload,headers=h)
            self.assertEqual(word.status_code,200)
            with ZipFile(BytesIO(word.data)) as z:
                xml=z.read("word/document.xml")
                self.assertIn(b'E4F1E5',xml)
                self.assertNotIn(b'EAF5F4',xml)
            self.debit.reset_mock()
            def convert(same_word,pages,*,timeout):
                self.debit.assert_not_called()
                self.assertEqual(pages,1)
                with ZipFile(BytesIO(word.data)) as w, ZipFile(BytesIO(same_word)) as p:
                    self.assertEqual(w.namelist(),p.namelist())
                    self.assertEqual({n:w.read(n) for n in w.namelist()},
                                     {n:p.read(n) for n in p.namelist()})
                return pdf()
            with patch.object(master.rpt_word_master_remote,"convert",side_effect=convert) as c:
                result=self.client.post(url,json={**self.payload,"format":"pdf"},headers=h)
            self.assertEqual(result.status_code,200)
            c.assert_called_once()
            self.debit.assert_called_once()

    def test_failed_or_invalid_pdf_never_debits(self):
        self.login()
        url="/api/kssr/sk/science/5p/download"
        for invalid in (TimeoutError(),RuntimeError(),b'obviously not PDF',pdf(pages=2),pdf(width=700)):
            with self.subTest(invalid=type(invalid).__name__):
                kwargs={"side_effect":invalid} if isinstance(invalid,Exception) else {"return_value":invalid}
                with patch.dict(os.environ,{master.FLAG:"1","CIKGULAJU_RPH_SUBJECT_PALETTE":"1"}), patch.object(master.rpt_word_master_remote,"convert",**kwargs):
                    out=self.client.post(url,json={**self.payload,"format":"pdf"},headers={"Origin":route.ORIGIN})
                self.assertEqual(out.status_code,503)
                self.assertEqual(out.get_json()["code"],"RPH_RENDER_UNAVAILABLE")
                self.assertIsNone(out.headers.get("Content-Disposition"))
                self.debit.assert_not_called()

    def test_only_published_when_flag_on(self):
        with patch.dict(os.environ,{master.FLAG:"1"}), patch.object(route,"RELEASE_APPROVED",True), patch.object(master,"document") as m:
            self.login()
            self.assertEqual(self.post().status_code,200)
            m.assert_not_called()
        with patch.dict(os.environ,{master.FLAG:"0"}), patch.object(master,"document") as m:
            out=self.client.post("/api/kssr/sk/science/5p/download",json=self.payload,headers={"Origin":route.ORIGIN})
            self.assertEqual(out.status_code,200)
            m.assert_not_called()
