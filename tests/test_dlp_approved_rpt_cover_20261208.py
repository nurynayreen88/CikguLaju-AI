from collections import Counter
from hashlib import sha256
from io import BytesIO
import os
import re
from unicodedata import normalize
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import fitz
from flask import Flask
from docx import Document
from docx.table import _Cell
from PIL import Image

from web import rpt_2027_all_http as http
from web import rpt_dlp_approved_cover_20261208 as approved
from web_v1_sessions import issue_session_ticket
from web_v1_telegram_auth_routes import COOKIE


class ApprovedCoverTest(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        self.c=app.test_client()
        self.secret="local DLP regression profile".ljust(40,".")
        self.accounts={11:{"telegram_user_id":11,"authenticated":True,"free_remaining":10},
                       12:{"telegram_user_id":12,"authenticated":True,"rakan_pembangun":True}}
        buf=BytesIO()
        Image.new("RGB",(88,120),(11,55,66)).save(buf,format="PNG")
        self.identity={"school":"Sekolah Kebangsaan Taman Seri Permai Indah",
                       "teacher":"Nurul Ain Maisarah binti Muhammad Syafiq Ahmad","logo":buf.getvalue()}
        cfg={"CIKGULAJU_WEB_SESSION_SECRET":self.secret,"account_backend":"supabase"}
        for p in (
            patch.dict(os.environ,{"CIKGULAJU_RPT_NATIVE_WORD_BATCH":"1","CIKGULAJU_RPT_FULL_STANDARDS_DLP":"1",
                                   "CIKGULAJU_DLP_PAIRED_MATH_YEARS":"3,4,5,6","CIKGULAJU_DLP_PAIRED_SCIENCE_YEARS":"2,3,6",
                                   approved._FLAG:"1"}),
            patch("web_v1_telegram_auth_routes._config",return_value=cfg),
            patch("web_v1_telegram_auth_routes._lookup",side_effect=lambda _,uid:self.accounts.get(uid)),
            patch("web.rpt_school_cover.school_identity",return_value=self.identity),
        ):
            p.start();self.addCleanup(p.stop)

    def login(self,uid):
        self.c.set_cookie(COOKIE,issue_session_ticket(uid,self.secret))

    def test_ten_effective_pdf_sources_and_profile(self):
        total=0
        for key,pins in approved.PINS.items():
            code,year=key.split(":")
            url=f"/api/rpt/2027/all/{code}/{year}.pdf"
            with self.subTest(key=key):
                self.c.delete_cookie(COOKIE)
                self.assertEqual(self.c.get(url).status_code,401)
                self.login(11)
                with patch.dict(os.environ,{approved._FLAG:"0"}):
                    before=self.c.get(url)
                self.assertEqual(before.status_code,200)
                self.assertEqual(sha256(before.data).hexdigest(),pins[-1])
                for uid in (11,12):
                    self.login(uid)
                    got=self.c.get(url)
                    self.assertEqual(got.status_code,200)
                    self.assertEqual(got.headers.get("X-RPT-Personalization-Mode"),"server-unified-v1")
                    self.assertEqual(got.headers["X-RPT-Source-SHA256"],sha256(got.data).hexdigest())
                    self.assertEqual(got.headers["X-RPT-Original-Source-SHA256"],pins[-1])
                    self.assertEqual(got.headers["Content-Disposition"],before.headers["Content-Disposition"])
                    with fitz.open(stream=got.data,filetype="pdf") as fresh,fitz.open(stream=before.data,filetype="pdf") as orig:
                        title="MATEMATIK" if code=="mathematics_dlp" else "SAINS"
                        text=" ".join(normalize("NFKC",fresh[0].get_text()).split())
                        self.assertIn(f"{title} (DLP) TAHUN {year}",text)
                        self.assertNotIn("Kumpulan",text)
                        self.assertEqual(self.identity["school"] in text,uid==12)
                        self.assertEqual(self.identity["teacher"] in text,uid==12)
                        self.assertEqual(bool(fresh[0].get_image_info()),uid==12)
                        self.assertEqual(len(fresh),len(orig))
                        removed=0
                        pdf_weeks=0
                        for i,p in enumerate(orig):
                            if not i:continue
                            q=fresh[i]
                            y=sorted(sp["bbox"][1] for block in q.get_text("dict")["blocks"]
                                     for line in block.get("lines",()) for sp in line["spans"]
                                     if re.fullmatch(r"Week [0-9]{2}",sp["text"].strip())
                                     and 34<sp["bbox"][0]<118)
                            if y:
                                borders=sorted({round(item[1].y,1) for draw in q.get_drawings() for item in draw["items"]
                                                if item[0]=="l" and abs(item[1].y-item[2].y)<.1
                                                and min(item[1].x,item[2].x)<45 and max(item[1].x,item[2].x)>120})
                                first=max(v for v in borders if v<y[0])
                                borders=[v for v in borders if v>=first]
                                self.assertEqual(len(borders),len(y)+1)
                                self.assertTrue(all(a<label<b for a,b,label in zip(borders,borders[1:],y)))
                                pdf_weeks+=len(y)
                            if approved._is_paired_source(key,pins[-1]) and "Lesson / Unit" in p.get_text():
                                def titles(page):
                                    return [approved._paired_text(" ".join(
                                        "".join(sp["text"] for sp in line["spans"]) for line in group))
                                        for group in approved._paired_groups(page)]
                                expected=[approved._paired_title(t) for t in titles(p)]
                                self.assertEqual(expected,titles(q))
                                self.assertEqual(p.rect,q.rect)
                                for lower,upper in ((0,118),(248,p.rect.width)):
                                    clip=fitz.Rect(lower,0,upper,p.rect.height)
                                    self.assertEqual(p.get_text(clip=clip).split(),q.get_text(clip=clip).split())
                                removed+=len(expected)
                            elif key in approved._SEQUENCE_COUNTS and "Lesson / Unit" in p.get_text():
                                expected,count=re.subn(r"(?m)^Lesson [0-9]{2,3} +","",p.get_text())
                                removed+=count
                                expected=expected.replace("Lesson / Unit","Topic / Unit")
                                self.assertEqual(Counter(expected.split()),Counter(q.get_text().split()))
                                self.assertEqual(p.rect,q.rect)
                            else:
                                self.assertEqual(p.get_text(),q.get_text())
                                self.assertEqual(p.get_pixmap().digest,q.get_pixmap().digest)
                            def links(d):
                                return [{k:v for k,v in l.items() if k not in ("id","xref")} for l in d.get_links()]
                            self.assertEqual(links(p),links(q))
                        self.assertEqual(pdf_weeks,35)
                        if key in approved._SEQUENCE_COUNTS:
                            self.assertEqual(removed,approved._SEQUENCE_COUNTS[key])
                        elif approved._is_paired_source(key,pins[-1]):
                            self.assertEqual(removed,approved._PAIRED_COUNTS[key])
                        if uid==12: total+=len(orig)-1
        self.assertGreater(total,115)

    @staticmethod
    def _week_cells(document):
        labels,kind=[],[]
        for table in document.tables:
            if " ".join(table.rows[0].cells[0].text.split())!="Week / Date (A / B)":
                continue
            for row in table.rows[1:]:
                tc=row._tr.tc_lst[0]
                vmerge=tc.xpath("./w:tcPr/w:vMerge")
                kind.append(vmerge[0].val if vmerge else None)
                value=_Cell(tc,table).text
                if value.strip():
                    labels.append(value)
        return labels,kind

    def test_word_only_replaces_first_cover_media_and_eligible_labels(self):
        for key in approved.PINS:
            code,year=key.split(":")
            url=f"/api/rpt/2027/all/{code}/{year}.docx"
            with self.subTest(key=key):
                self.login(11)
                self.assertEqual(self.c.get(url).status_code,403)
                self.login(12)
                with patch.dict(os.environ,{approved._FLAG:"0"}):
                    before=self.c.get(url)
                self.assertEqual(before.status_code,200,before.get_data(as_text=True)[:100] if before.status_code!=200 else "")
                after=self.c.get(url)
                self.assertEqual(after.status_code,200,after.get_json() if after.is_json else "")
                self.assertEqual(after.headers["X-RPT-Source-SHA256"],sha256(after.data).hexdigest())
                old_dates,_ = self._week_cells(Document(BytesIO(before.data)))
                new_dates,physical = self._week_cells(Document(BytesIO(after.data)))
                self.assertEqual(old_dates,new_dates)
                self.assertEqual(len(new_dates),35)
                self.assertEqual(physical.count("restart"),35)
                self.assertEqual(physical.count("continue"),66 if code=="mathematics_dlp" else 35)
                self.assertNotIn(None,physical)
                with ZipFile(BytesIO(before.data)) as a,ZipFile(BytesIO(after.data)) as b:
                    self.assertEqual(a.namelist(),b.namelist())
                    changed=[n for n in a.namelist() if n!="docProps/core.xml" and a.read(n)!=b.read(n)]
                    cover_files=[n for n in changed if n.startswith("word/media/") and n.endswith(".png")]
                    self.assertEqual(len(cover_files),1,changed)
                    if key not in approved._SEQUENCE_COUNTS and key not in approved._PAIRED_COUNTS:
                        self.assertEqual(changed,cover_files)
                        continue
                    self.assertEqual(set(changed),set(cover_files+["word/document.xml"]))
                    from lxml import etree
                    w={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                    a_pars,b_pars=([ "".join(el.xpath(".//w:t/text()",namespaces=w))
                                    for el in etree.fromstring(z.read("word/document.xml")).xpath(".//w:p",namespaces=w)]
                                   for z in (a,b))
                    self.assertEqual(len(a_pars),len(b_pars))
                    changes=[(l,r) for l,r in zip(a_pars,b_pars) if l!=r]
                    if key in approved._PAIRED_COUNTS:
                        self.assertEqual(sum(l.startswith("Session ") for l,_ in changes),approved._PAIRED_COUNTS[key])
                        for l,r in changes:
                            self.assertEqual(r,"Topic / Unit" if l=="Lesson / Unit" else approved._paired_title(l))
                        continue
                    self.assertEqual(sum(bool(re.match(r"^Lesson [0-9]{2,3} ",l)) for l,_ in changes),
                                     approved._SEQUENCE_COUNTS[key])
                    for l,r in changes:
                        self.assertEqual(r,"Topic / Unit" if l=="Lesson / Unit" else
                                         re.sub(r"^Lesson [0-9]{2,3} +","",l))

    def test_composite_format_retains_titles_parts_and_reserve_reference(self):
        self.assertEqual(approved._paired_title(
            "Session 1 L01: Lesson 01 Observe Unit 1 L02 (part 2): Lesson 02 Classify Unit 1"),
            "Observe Unit 1 Part 2: Classify Unit 1")
        self.assertEqual(approved._paired_title("Session 2 Reserve / PBD — reference L06"),
                         "Reserve / PBD — reference L06")
        self.assertEqual(approved._paired_title("Session 1 R03: Review 03 Air and water"),
                         "Review Air and water")
        with self.assertRaises(ValueError):
            approved._paired_title("Session 1 L01: Lesson 42 Unmatched title")

    def test_legacy_variant_and_profile_failure_keep_original_response(self):
        self.login(12)
        url="/api/rpt/2027/all/mathematics_dlp/2.pdf"
        for env in ({"CIKGULAJU_RPT_FULL_STANDARDS_DLP":"0"},{}):
            with patch.dict(os.environ,env),patch("web.rpt_school_cover.school_identity",side_effect=OSError):
                actual=self.c.get(url)
                with patch.dict(os.environ,{approved._FLAG:"0"}):
                    base=self.c.get(url)
                self.assertEqual(actual.status_code,200)
                self.assertEqual(actual.data,base.data)
                self.assertNotIn("X-RPT-Personalization-Mode",actual.headers)

    def test_full_standards_pdf_before_paired_selection(self):
        self.login(11)
        with patch.dict(os.environ,{"CIKGULAJU_DLP_PAIRED_MATH_YEARS":"",
                                    "CIKGULAJU_DLP_PAIRED_SCIENCE_YEARS":""}):
            for key,pins in approved.PINS.items():
                code,year=key.split(":")
                got=self.c.get(f"/api/rpt/2027/all/{code}/{year}.pdf")
                self.assertEqual(got.status_code,200)
                self.assertEqual(got.headers["X-RPT-Original-Source-SHA256"],pins[0])
                self.assertEqual(got.headers["X-RPT-Personalization-Mode"],"server-unified-v1")
