from collections import Counter
from hashlib import sha256
from io import BytesIO
import os
import re
from unicodedata import normalize
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
import fitz
from docx import Document
from flask import Flask
from PIL import Image
from web import rpt_2027_all_http as http
from web import rpt_sk_approved_cover_20261208 as approved
from web.rpt_compact_pdf import _GROUPED_APPROVED

ENV={"CIKGULAJU_RPT_NATIVE_WORD_BATCH":"1","CIKGULAJU_RPT_NATIVE_RTL_WORD":"1",
     "CIKGULAJU_ENGLISH_2027_INTEGRATED_RPH_ENABLED":"1",approved.FLAG:"1"}


class Run(TestCase):
    def setUp(self):
        app=Flask(__name__);app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        self.c=app.test_client()
        b=BytesIO();Image.new("RGB",(100,120),(22,78,98)).save(b,format="PNG")
        self.identity={"teacher":"Nurul Ain Maisarah binti Muhammad Syafiq Ahmad",
                       "school":"Sekolah Kebangsaan Taman Seri Permai Indah","logo":b.getvalue()}
        self.account={}
        for p in (patch.dict(os.environ,ENV),patch.object(http,"_account",side_effect=lambda:(self.account,None)),
                  patch("web.rpt_school_cover.school_identity",return_value=self.identity),
                  patch("web_v1_telegram_auth_routes._config",return_value={"account_backend":"supabase"})):
            p.start();self.addCleanup(p.stop)

    @staticmethod
    def _row_and_date_projection(raw,subject,compact):
        left = (137.75 if compact else 147) if subject=="matematik" else (165.15 if compact else 155.95)
        dates,rows={},[]
        with fitz.open(stream=raw,filetype="pdf") as doc:
            for page in list(doc)[1:]:
                data=page.get_text("dict")["blocks"]
                lines=[ln for block in data for ln in block.get("lines",())]
                spans=[sp for ln in lines for sp in ln["spans"]]
                marks=[]
                for ln in lines:
                    text="".join(sp["text"] for sp in ln["spans"] if 12<sp["bbox"][0]<left-7).strip()
                    if re.match(r"^(?:M[0-9]{2}\b|[AB]\s*[:0-9])",text):
                        marks.append((ln["bbox"][1],text))
                week=None
                for _,text in sorted(marks):
                    if re.fullmatch(r"M[0-9]{2}",text):
                        week=text
                        dates.setdefault(week,{"A":set(),"B":set()})
                    elif week:
                        canonical="".join(c.casefold() for c in normalize("NFKC",text) if c.isalnum())
                        dates[week][canonical[0].upper()].add(canonical[1:])
                headings=[sp["bbox"][3] for sp in spans
                          if "Minggu dan tarikh" in sp["text"] and sp["bbox"][0]<110]
                if not headings:
                    continue
                hlines=sorted({round(item[1].y,2) for draw in page.get_drawings() for item in draw["items"]
                               if item[0]=="l" and abs(item[1].y-item[2].y)<.1
                               and abs(item[1].x-item[2].x)>300})
                bottom=min(y for y in hlines if y>=max(headings)-.2)
                ys=[y for y in hlines if y>=bottom]
                for a,b in zip(ys,ys[1:]):
                    text=page.get_text(clip=fitz.Rect(left-.8,a+.1,page.rect.width,b-.1))
                    text=re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)","-",text)

                    row=Counter(text.split())
                    if row:
                        rows.append(row)
        return dates,rows

    def test_data_and_pdf_for_all_verified_variants(self):
        for key,(_,label,pins) in approved.ENTRIES.items():
            subject,year=key.split(":")
            url=f"/api/rpt/2027/all/{subject}/{year}.pdf"
            for compact in ("0","1"):
                with self.subTest(key=key,compact=compact),patch.dict(os.environ,{"CIKGULAJU_RPT_COMPACT_PDF_BATCH":compact}):
                    self.account={}
                    with patch.dict(os.environ,{approved.FLAG:"0"}):
                        old=self.c.get(url)
                    self.assertEqual(old.status_code,200)
                    self.assertEqual(sha256(old.data).hexdigest(),pins[int(compact)])
                    if key in _GROUPED_APPROVED and compact=="0":
                        with patch.dict(os.environ,{approved.FLAG:"0","CIKGULAJU_RPT_COMPACT_PDF_BATCH":"1"}):
                            display_ref=self.c.get(url)
                        self.assertEqual(sha256(display_ref.data).hexdigest(),pins[1])
                        raw_weeks,raw_rows=self._row_and_date_projection(old.data,subject,0)
                        grouped_weeks,grouped_rows=self._row_and_date_projection(display_ref.data,subject,1)
                        self.assertEqual(len(raw_weeks),44)
                        self.assertTrue(all(d["A"] and d["B"] for d in raw_weeks.values()))
                        self.assertEqual(raw_weeks,grouped_weeks)
                        self.assertEqual(len(raw_rows),126 if subject=="matematik" else (125 if year=="5" else 98))
                        self.assertEqual(raw_rows,grouped_rows)
                        with fitz.open(stream=old.data,filetype="pdf") as x,fitz.open(stream=display_ref.data,filetype="pdf") as y:
                            self.assertEqual(approved._notes(x,key),approved._notes(y,key))
                    else:
                        display_ref=old
                    if compact=="1":
                        self.account={"telegram_user_id":42,"rakan_pembangun":True}
                    fresh=self.c.get(url)
                    self.assertEqual(fresh.status_code,200)
                    self.assertEqual(fresh.headers.get("X-RPT-Personalization-Mode"),"server-unified-v1")
                    self.assertEqual(fresh.headers["X-RPT-Source-SHA256"],sha256(fresh.data).hexdigest())
                    self.assertEqual(fresh.headers["Content-Disposition"],old.headers["Content-Disposition"])
                    self.assertEqual(fresh.headers["X-RPT-Original-Source-SHA256"],
                                     sha256(display_ref.data).hexdigest())
                    with fitz.open(stream=display_ref.data,filetype="pdf") as a,fitz.open(stream=fresh.data,filetype="pdf") as b:
                        notes=approved._notes(a,key)
                        front=" ".join(normalize("NFKC",b[0].get_text()).split())
                        self.assertIn(f"{label.upper()} TAHUN {year}",front)
                        self.assertEqual(self.identity["school"] in front,compact=="1")
                        self.assertEqual(self.identity["teacher"] in front,compact=="1")
                        self.assertEqual(len(b),len(a)+bool(notes))
                        if a.get_toc():
                            self.assertEqual(b.get_toc(),[[1,"Peruntukan PdP",len(b)]])
                        removed=0
                        for i in range(1,len(a)):
                            p,q=a[i],b[i]
                            old_text=p.get_text()
                            math=subject=="matematik"
                            heading="Lesson" if math else "PdP dan unit"
                            if key in approved._SEQUENCE_COUNTS and heading in old_text:
                                wanted=Counter(old_text.split())
                                wanted.subtract(heading.split())
                                wanted.update(("Tempoh" if math else "Unit dan tajuk").split())
                                ordinal_pattern=r"[0-9]{3}" if math else r"PdP [0-9]{3}"
                                left=(137.75,147) if math else (155.95,165.15)
                                for block in p.get_text("dict")["blocks"]:
                                    for line in block.get("lines",()):
                                        for span in line["spans"]:
                                            value=span["text"].strip()
                                            if min(abs(span["bbox"][0]-x) for x in left)<=.3 and re.fullmatch(ordinal_pattern,value):
                                                wanted.subtract(value.split())
                                                removed+=1
                                self.assertEqual(+wanted,Counter(q.get_text().split()))
                                self.assertEqual(p.rect,q.rect)
                            else:
                                self.assertEqual(old_text,q.get_text())
                                self.assertEqual(p.get_pixmap().digest,q.get_pixmap().digest)
                            no_id=lambda t:[{k:v for k,v in d.items() if k not in ("id","xref")} for d in t.get_links()]
                            self.assertEqual(no_id(p),no_id(q))
                        if key in approved._SEQUENCE_COUNTS:
                            self.assertEqual(removed,approved._SEQUENCE_COUNTS[key])
                        if notes:
                            text=" ".join(normalize("NFKC",b[-1].get_text()).split())
                            for n in notes:self.assertIn(" ".join(normalize("NFKC",n).split()),text)

    def test_word_native_body_and_notes(self):
        chosen=os.environ.get("SK_TEST_SUBJECT","")
        for key,(_,label,pins) in approved.ENTRIES.items():
            subject,year=key.split(":")
            if chosen and subject!=chosen:
                continue
            url=f"/api/rpt/2027/all/{subject}/{year}.docx"
            with self.subTest(key=key):
                self.account={}
                self.assertEqual(self.c.get(url).status_code,403)
                self.account={"telegram_user_id":42,"rakan_pembangun":True}
                with patch.dict(os.environ,{approved.FLAG:"0"}):
                    old=self.c.get(url)
                fresh=self.c.get(url)
                self.assertEqual(old.status_code,200)
                self.assertEqual(fresh.status_code,200)
                a=Document(BytesIO(old.data));b=Document(BytesIO(fresh.data))
                if key in approved._SEQUENCE_COUNTS:
                    old_lines=[p.text for table in a.tables for row in table.rows for cell in row.cells for p in cell.paragraphs]
                    approved._numberless_word(a,key)
                    new_lines=[p.text for table in a.tables for row in table.rows for cell in row.cells for p in cell.paragraphs]
                    self.assertEqual(len(old_lines),len(new_lines))
                    pattern=r"[0-9]{3}" if subject=="matematik" else r"PdP [0-9]{3}"
                    self.assertEqual(sum(bool(re.fullmatch(pattern,l)) and not r
                                         for l,r in zip(old_lines,new_lines)),approved._SEQUENCE_COUNTS[key])
                ax=list(a._element.body);bx=list(b._element.body)
                self.assertEqual([n.xml for n in ax[:-1]],[n.xml for n in bx[:len(ax)-1]])
                self.assertEqual([x._tbl.xml for x in a.tables],[x._tbl.xml for x in b.tables])
                with ZipFile(BytesIO(old.data)) as original,ZipFile(BytesIO(fresh.data)) as updated:
                    pics=[p for p in original.namelist() if p.startswith("word/media/")]
                    self.assertEqual(len(pics),1)
                    self.assertNotEqual(original.read(pics[0]),updated.read(pics[0]))
                self.assertEqual(any(p.text=="Catatan dan rujukan asal" for p in b.paragraphs), subject in ("english","sains"))
