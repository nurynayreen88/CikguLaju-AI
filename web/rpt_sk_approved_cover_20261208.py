"""RBT covers for matched KSSR SK native downloads. Preserve original body."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import logging
import os
import re
from pathlib import Path

FLAG="CIKGULAJU_RPT_SK_APPROVED_COVER"
_ASSET=Path(__file__).resolve().parents[1]/"rpt_2027"/"sk_covers"/"rbt-2027.pdf"
_ASSET_SHA="47b66d7ce9c9c1931c002c30a945a8eeb67e06999c2fa4d1a3062625b23d1a7a"
_LOG=logging.getLogger(__name__)
ENTRIES= \
{'matematik:4': (0, 'Matematik SK', ('57f3e88155422c3f34327145beaae8067b114fb01cf65f2b231d17f378b05de3', '657b4e75a6ba0ba5fcc28f753073363b5c2088643aa49c421c38d5bf500eb161')),
 'matematik:5': (1, 'Matematik SK', ('c740fb70bfa711b8ebdd54dbaf6b13aeb9c66018bf9dda1b7b3d1153ddaf4909', '8e0532415f3ea4727fb5d5ac90f85070a45fd81153e59cf3054491e1ba34ecf0')),
 'matematik:6': (2, 'Matematik SK', ('1eda26ae8a13fda98535ce95e62e0f94ebfe7924106127df3581c21a55720847', '10a6100bee9102cf81eb0f935a430e09ac45f394c280560defd25b21b2082715')),
 'sains:5': (3, 'Sains SK', ('281d25b8b37cfda50caa22ebcc9ee235767e1bfb4a8a4cfad171a5bf324a1e8b', 'b538d181faa44c789bad94f8e4d8e59981a1bdcfd48f82e8cedb90ef520b0227')),
 'sains:6': (4, 'Sains SK', ('0f168595c8c6259c455f143aeeb98489152a85cc599e5c1d60db88d19503d477', '31a8c96863f6de47dae0dc996a192024c26f04edc8039e6b9616385baf8efe02')),
 'english:2': (5, 'English (SK)', ('7cd4dd1eabd568dcaa9de3faba1fa0de3c4f8469ed69c3df7101b7c74a8600e9', 'a454ad9f05ad300debb592be93fe23a2c95650ebab13441b42c093ed5a888260')),
 'english:3': (6, 'English (SK)', ('55528e8481f9af52386d6f7b898458aad80dcf1996f70c6b424a10da89515eb2', '363620bd42c9adecef4e3c68147e31fd8aaa369d09b137dc2af7c72c3ccee140')),
 'english:4': (7, 'English (SK)', ('0e72c8e993c9ef9e0d8112872b343cf58efcb512400a76d355d65bfdb4cb347e', 'f25c4ca3ce70d0af2e043f784261bee438770d21919f9601acfa89777d032ef2')),
 'english:5': (8, 'English (SK)', ('5a58b042920643d342060a7d9634481c57e67261245ca6b98b416aa470020019', '04ec51c3624d8a45fa33334ff2d94fa3af269fd51e7e1f2caaabd84af20e2805')),
 'english:6': (9, 'English (SK)', ('f9c8ca388328f123aad9202e26397eeb1fae5359ac1e9b1fbda1004541fda34f', '0cadc9e1c0e1d92f4dfcffd12315274b1173d93ade0e89b08af8d14b26eb4ad2')),
 'pendidikan_islam:2': (10, 'Pendidikan Islam SK', ('79129ba5613f672cb105fb2621252283dfa7bb76ccc67cee0842d0339e50c92e', 'f3f9250213664c8d73c44cf6cc37594fe8e6ac8060983d83340d187bcd1e808d')),
 'pendidikan_islam:3': (11, 'Pendidikan Islam SK', ('134253d2bc89c1736347df70e3e2929ab94e537e14869c69c0bf559fae7e5a33', 'e460aee63f064aa19e92debe9b08002a70e0f709297ddedcc264c90b5d89bb02')),
 'pendidikan_islam:4': (12, 'Pendidikan Islam SK', ('e77bfd0654b5bf687bbb74fbc5c1d22a3c088adb735e0b6e62e001899a941e74', '023d9d747bf7d8aba800976166217183dc4adac23c2595fc5e7c2bfbbecadc4b')),
 'pendidikan_islam:5': (13, 'Pendidikan Islam SK', ('f8830f4efbcd8bf26a33acb804ee2673e5dabdc354b8dfe34bb5d21bce1fc159', '91531ca7a9a7f9fc5568788003745003b81c89be7d75f05272d88b4a136dbfb1')),
 'pendidikan_islam:6': (14, 'Pendidikan Islam SK', ('b993b3cf5baeebc4e67d37456b5b2e12955a0d4373a5dc29b5014fc4fb98f41f', 'ff2f65f04370367c26db3cd0c8d915b2453d60331cde5be5b5fd19f1dac43f95')),
 'bahasa_arab:2': (15, 'Bahasa Arab SK', ('ed5699127c118f28fe86cff6edef6e8ee85e7d787e5ef753cb251a771b4ea4b7', 'fa8bba5a11623b7dadba65d26677981f821247d67cf8ceecb23c7d9f2cd74dff')),
 'bahasa_arab:3': (16, 'Bahasa Arab SK', ('c91f7b38a059ee9a208f852a3b371ee606326aa4d50e5742dc523efc68743d3b', 'd47aa6f0987380dba0d6699757c017aa94fb4b8e38152c8080a1cd3105a2f8e0')),
 'bahasa_arab:4': (17, 'Bahasa Arab SK', ('8b979445bcf8bc1663e4fc4196da11bb9a32fd756f5c916ace6503be059ae217', '1158805d51a35dffdb3ce4bab61e79d93f5e4b48c3339d16a9d897301624c316')),
 'bahasa_arab:5': (18, 'Bahasa Arab SK', ('be92eff7fc8b1017f88641bbe2ad1227b26436b41cf3f9e327b632de1d52b0ca', '55e1e48c83cfd4ce3e92c03903c58ab9287454ef8421aae75870b5a199124ab0')),
 'bahasa_arab:6': (19, 'Bahasa Arab SK', ('279d576410b261261190e3a8cb146cbd333bea5f04d31f5bd4711130cfdc4f30', 'd65b0d9cd8d555520157828255215772773787a97b21f21e27c8312450cac40b'))}



_SEQUENCE_COUNTS = {
    "matematik:4": 117, "matematik:5": 117, "matematik:6": 117,
    "sains:5": 116, "sains:6": 89,
}
_MATH_ORDINAL = re.compile(r"[0-9]{3}")
_SCIENCE_ORDINAL = re.compile(r"PdP ([0-9]{3})")
_MINUTES = re.compile(r"(?:30|60) min(?:it)?")


def _validate_ordinals(key, numbers):
    if len(numbers) != _SEQUENCE_COUNTS[key] or len(set(numbers)) != len(numbers):
        raise ValueError("Unexpected KSSR timetable lesson count")
    if key.startswith("matematik:") and sorted(numbers) != list(range(1, 118)):
        raise ValueError("Unexpected KSSR Mathematics lesson sequence")


def _numberless_word(doc, key):
    math = key.startswith("matematik:")
    desired_heading = "Lesson" if math else "PdP dan unit"
    new_heading = "Tempoh" if math else "Unit dan tajuk"
    label = _MATH_ORDINAL if math else _SCIENCE_ORDINAL
    headings, rows, numbers = [], [], []
    for table in doc.tables:
        if len(table.rows[0].cells) < 2:
            continue
        first_cell, heading = table.rows[0].cells[:2]
        if not first_cell.text.startswith("Minggu dan tarikh") or heading.text != desired_heading:
            continue
        titles = [r for p in heading.paragraphs for r in p.runs if r.text]
        if len(titles) != 1 or titles[0].text != desired_heading:
            raise ValueError("Unexpected KSSR heading runs")
        headings.append(titles[0])
        for row in table.rows[1:]:
            cell = row.cells[1]
            first, *rest = cell.text.split("\n")
            match = label.fullmatch(first)
            if not match:
                continue
            nearby = _MINUTES.fullmatch(rest[0]) if math and rest else rest and rest[0].startswith("Unit ")
            if not nearby:
                raise ValueError("Unexpected KSSR context for lesson number")
            prefix = [r for r in cell.paragraphs[0].runs if r.text]
            if not prefix or not (prefix[0].text == first or prefix[0].text.startswith(first + "\n")):
                raise ValueError("Unexpected Word run for KSSR lesson number")
            rows.append((prefix[0], first))
            numbers.append(int(match[0] if math else match[1]))
    _validate_ordinals(key, numbers)
    for run, first in rows:
        run.text = run.text[len(first):]
    for run in headings:
        run.text = new_heading


def _numberless_pdf(doc, key):
    """Redact only the exact, independently identified displayed ordinal glyphs."""
    import fitz

    math = key.startswith("matematik:")
    desired_heading = "Lesson" if math else "PdP dan unit"
    new_heading = "Tempoh" if math else "Unit dan tajuk"
    label = _MATH_ORDINAL if math else _SCIENCE_ORDINAL
    plans, numbers = [], []
    for page in list(doc)[1:]:
        spans = [s for block in page.get_text("dict")["blocks"]
                 for line in block.get("lines", ()) for s in line["spans"]]
        headings = [s for s in spans if s["text"].strip() == desired_heading
                    and 110 <= s["bbox"][0] <= 230 and s["bbox"][1] < 150]
        if not headings:
            continue
        if len(headings) != 1:
            raise ValueError("Unexpected KSSR PDF timetable heading")
        h = headings[0]
        hits = []
        for s in spans:
            column_lefts = (137.75, 147) if math else (155.95, 165.15)
            if min(abs(s["bbox"][0] - x) for x in column_lefts) > .3 or s["bbox"][1] <= h["bbox"][3]:
                continue
            match = label.fullmatch(s["text"].strip())
            if not match or not any(
                abs(n["bbox"][0] - s["bbox"][0]) <= .2
                and 8 <= n["bbox"][1] - s["bbox"][1] <= 15
                and (_MINUTES.fullmatch(n["text"].strip()) if math else n["text"].strip().startswith("Unit "))
                for n in spans
            ):
                continue
            hits.append(fitz.Rect(s["bbox"]))
            numbers.append(int(match[0] if math else match[1]))
        plans.append((page.number, h, hits))
    _validate_ordinals(key, numbers)
    for n, h, hits in plans:
        page = doc[n]
        for rect in hits + [fitz.Rect(h["bbox"])]:
            page.add_redact_annot(rect, fill=False, cross_out=False)
        page.apply_redactions(images=0, graphics=0, text=0)
        color = tuple(((h["color"] >> i) & 255) / 255 for i in (16, 8, 0))
        page.insert_text(h["origin"], new_heading, fontsize=h["size"], fontname="hebo", color=color)


def enabled(key):
    return key in ENTRIES and os.environ.get(FLAG)=="1"


@lru_cache(maxsize=1)
def _covers():
    a=_ASSET.read_bytes()
    if sha256(a).hexdigest()!=_ASSET_SHA:
        raise ValueError("KSSR cover bundle mismatch")
    return a


def _normalized(value):
    return " ".join(value.split())


def _notes(src,key):
    # A mismatch falls back to the existing route, rather than hiding any content.
    import fitz
    subject,year=key.split(":")
    p=src[0]
    if p.rotation or p.first_annot or p.first_widget or p.get_links():
        raise ValueError("Unsupported existing cover")
    if subject=="english":
        title=p.get_textbox(fitz.Rect(25,70,800,92))
        footer=p.get_textbox(fitz.Rect(25,563,754,580))
        body=p.get_textbox(fitz.Rect(25,310,805,531))
        if ("160 SOW Lessons in 142 teaching sessions" not in title or
            "One 60-minute session" not in footer or
            "2027 planning dates" not in body or "Sources:" not in body):
            raise ValueError("English RPT scheduling notes do not match")
        return [title.strip(),footer.strip(),*body.strip().splitlines()]
    if subject=="sains":
        body=p.get_textbox(fitz.Rect(28,248,805,355))
        if "Peruntukan PdP" not in body or "Sumber:" not in body:
            raise ValueError("Sains planning notes do not match")
        return body.strip().splitlines()
    label={"matematik":"MATEMATIK","pendidikan_islam":"PENDIDIKAN ISLAM","bahasa_arab":"BAHASA ARAB"}[subject]
    expected=(f"LOGO SEKOLAH RANCANGAN PENGAJARAN TAHUNAN 2027 {label} | TAHUN {year} "
              "NAMA SEKOLAH __________________________________________ NAMA GURU __________________________________________")
    if _normalized(p.get_text())!=expected:
        raise ValueError("Unexpected additional cover content")
    return []


def _front(dst,key,identity):
    import fitz
    from web.kp2027_year1_rpt_personalize import _identity_fields
    from web.rpt_approved_cover_20261201 import _fill

    school,teacher,_,logo=_identity_fields(identity or {})
    idx,label,_=ENTRIES[key]
    year=key.split(":")[1]
    with fitz.open(stream=_covers(),filetype="pdf") as a:
        if len(a)!=len(ENTRIES):raise ValueError("KSSR cover packet incomplete")
        dst.insert_pdf(a,from_page=idx,to_page=idx)
    p=dst[0]
    if f"{label.upper()} TAHUN {year}" not in _normalized(p.get_text()):
        raise ValueError("KSSR cover label mismatch")
    if logo:
        p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),stream=logo,keep_proportion=True)
    _fill(p,(65,149,p.rect.width-65,181),school,20,"center")
    _fill(p,(348,406,607,433),teacher,12,"left")
    return bool(school),bool(teacher),bool(logo)


def replace_pdf(content,key,digest,account,paid):
    if not enabled(key) or digest not in ENTRIES[key][2] or sha256(content).hexdigest()!=digest:
        return None
    try:
        import fitz
        from html import escape

        with fitz.open(stream=content,filetype="pdf") as src,fitz.open() as dst:
            if len(src)<2 or src.embfile_count():
                return None
            notes=_notes(src,key)
            toc=src.get_toc()
            if toc and not (key.startswith("sains:") and toc==[[1,"Peruntukan PdP",1]] and notes):
                return None
            identity=None
            if paid:
                from web.rpt_school_cover import school_identity
                from web_v1_telegram_auth_routes import _config
                cfg=_config()
                if not cfg or cfg.get("account_backend")!="supabase":
                    return None
                identity=school_identity(cfg,account["telegram_user_id"],allow_teacher_only=True)
            tags=_front(dst,key,identity)
            dst.insert_pdf(src,from_page=1)
            if notes:
                p=dst.new_page(width=dst[0].rect.width,height=dst[0].rect.height)
                html="<h2>Catatan dan rujukan asal</h2>"+"".join("<p>"+escape(text)+"</p>" for text in notes)
                spare,_=p.insert_htmlbox(fitz.Rect(44,44,p.rect.width-44,p.rect.height-44),html,css="body{font-family:sans-serif;font-size:11pt}",scale_low=.85)
                if spare<0:raise ValueError("KSSR notes do not fit")
            if toc:
                dst.set_toc([[1,"Peruntukan PdP",len(dst)]])
            if len(dst)!=len(src)+bool(notes):raise ValueError("KSSR PDF page count mismatch")
            dst.set_metadata(src.metadata)
            if key in _SEQUENCE_COUNTS:
                try:
                    with fitz.open(stream=dst.tobytes(), filetype="pdf") as formatted:
                        _numberless_pdf(formatted, key)
                        return formatted.tobytes(garbage=4,deflate=True),tags
                except Exception:
                    _LOG.warning("KSSR number column unknown; retaining approved PDF")
            return dst.tobytes(garbage=4,deflate=True),tags
    except Exception:
        _LOG.warning("Approved KSSR PDF cover unavailable; retaining existing download")
        return None


def replace_word(original,pdf,lock,key,identity):
    if not enabled(key) or sha256(pdf).hexdigest() not in ENTRIES[key][2]:
        return None
    try:
        import fitz
        from docx import Document
        from docx.oxml.ns import qn
        from docx.shared import Pt
        from web.rpt_native_word_cover import cover_png
        from zipfile import ZipFile

        doc=Document(BytesIO(original))
        anchors=doc.paragraphs[0]._p.xpath(".//wp:anchor")
        if len(anchors)!=1 or len(doc._element.xpath(".//a:blip"))!=1:
            return None
        blip,=anchors[0].xpath(".//a:blip")
        img=doc.part.related_parts[blip.get(qn("r:embed"))]
        if img.content_type!="image/png" or img.blob!=cover_png(pdf,lock,key):
            return None
        with fitz.open(stream=pdf,filetype="pdf") as src,fitz.open() as dst:
            notes=_notes(src,key)
            _front(dst,key,identity)
            png=dst[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
        body_xml = None
        if key in _SEQUENCE_COUNTS:
            try:
                from lxml import etree
                _numberless_word(doc, key)
                body_xml = etree.tostring(doc._element, encoding="UTF-8",
                                          xml_declaration=True, standalone=True)
            except Exception:
                _LOG.warning("KSSR number column unknown; retaining approved Word tables")
        o=BytesIO()
        if notes:
            body=list(doc._element.body)
            saved=[x.xml for x in body[1:-1]]
            title=doc.add_paragraph()
            title.paragraph_format.page_break_before=True
            title.paragraph_format.space_after=Pt(10)
            run=title.add_run("Catatan dan rujukan asal")
            run.bold=True
            run.font.size=Pt(14)
            for note in notes:
                p=doc.add_paragraph(note)
                p.paragraph_format.space_after=Pt(4)
            if [x.xml for x in list(doc._element.body)[1:len(body)-1]]!=saved:
                raise ValueError("KSSR note insertion changed the teaching body")
            img._blob=png
            doc.save(o)
        else:
            member=str(img.partname).lstrip("/")
            with ZipFile(BytesIO(original)) as a,ZipFile(o,"w") as b:
                for e in a.infolist():
                    data = png if e.filename == member else body_xml if body_xml is not None and e.filename == "word/document.xml" else a.read(e)
                    b.writestr(e,data)
        return o.getvalue()
    except Exception:
        _LOG.warning("Approved KSSR Word cover unavailable; retaining existing download")
        return None


def download_if_approved(content,key,digest,account,paid,filename):
    revised=replace_pdf(content,key,digest,account,paid)
    if revised is None:
        return None
    from flask import send_file
    output,(school,teacher,logo)=revised
    response=send_file(BytesIO(output),mimetype="application/pdf",as_attachment=True,
                       conditional=False,download_name=filename)
    response.headers["Cache-Control"]="private, no-store"
    response.headers["X-RPT-Source-SHA256"]=sha256(output).hexdigest()
    response.headers["X-RPT-Original-Source-SHA256"]=digest
    response.headers["X-RPT-Personalization-Allowed"]="1" if paid else "0"
    response.headers["X-RPT-Personalization-Mode"]="server-unified-v1"
    response.headers["X-RPT-Personalization-Applied"]="1" if school or teacher or logo else "0"
    response.headers["X-RPT-Has-School"]="1" if school else "0"
    response.headers["X-RPT-Has-Teacher"]="1" if teacher else "0"
    response.headers["X-RPT-Has-Logo"]="1" if logo else "0"
    return response
