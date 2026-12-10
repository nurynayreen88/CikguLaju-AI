"""Cover-only replacement of seven immutable KP2027 combined RPT editions."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import logging
import os
from pathlib import Path

FLAG="CIKGULAJU_RPT_KP_BASIC_APPROVED_COVER"
_ASSET=Path(__file__).resolve().parents[1]/"rpt_2027"/"kp_rbt_covers"/"basic-2027.pdf"
_ASSET_SHA="15a9e7cad5e48a84459c484a6c91a6561a475f876fe4b4b15c055048a864c74d"
_LOG=logging.getLogger(__name__)
ENTRIES= \
{'bahasa_melayu': (0,
                   {'pdf': 'f4e1fc79fbe9e19d81377bd9b526015e47f746e5711ff4160bce90bbdab58c0e',
                    'docx': '6e45d067b8d2ec60f232e78044f822032ffe177b672f7127be902fafdf67e519'}),
 'matematik': (1,
               {'pdf': 'b2e00d75a54d65f1fd5c94a4e0e76337c60acd4b52923eee5f26eb1731f5958b',
                'docx': '28fd40bbfd4ecd0e69a6d14f0abd0840ff6d99e1d0c1c85ff7a6cf52929d16b4'}),
 'alam_dan_manusia': (2,
                      {'pdf': '2ca0b21181de2c248fa6e54a633252ca8dcbf987b4d4924b8df3e1d18ad80363',
                       'docx': '8417414de59906329f74b92b547e04208f2b8a26e84dc382640ccaf6a47c0420'}),
 'bahasa_inggeris_sk': (3,
                        {'pdf': '3b292711886206522cafcb804335e74093b82054feb1e4f169fc3dd52d0503b9',
                         'docx': 'd9d289318f9391aa8011ee364414c512731b1d66a123c4318e1a5aba8858e2e3'}),
 'bahasa_arab': (4,
                 {'pdf': '64085e1f26de492918149e0e4191dfa2482b762279672774afd99d7f9697ab38',
                  'docx': '03484bf30df6a2ec3fee9546faa7261e6afcecef6b27adf0e3fad211ccfb6786'}),
 'pendidikan_islam': (5,
                      {'pdf': 'b24c076e6ba1704bdeab13620db0baf5897a8983aba623ff178cde057cefafbf',
                       'docx': '610beee63fdcde7782e707b5bbd956b08ed7430798b52df1a455757da823d88a'}),
 'pendidikan_moral': (6,
                      {'pdf': '3edbd10ae80036dcd58f6f3cf584da11d9d72e481e91c48441320e8a29c61eb9',
                       'docx': 'e7234253233280dc34dd9be352aea475c304d00071d79a573ca52f3edc79f2bd'})}


@lru_cache(maxsize=1)
def _packet():
    raw=_ASSET.read_bytes()
    if sha256(raw).hexdigest()!=_ASSET_SHA:raise ValueError("KP2027 cover asset changed")
    return raw


def _front(doc,key,fields):
    import fitz
    from web.rpt_approved_cover_20261201 import _fill
    idx=ENTRIES[key][0] if key in ENTRIES else TEXTBOOK[key][0]
    school,teacher,_,logo=fields
    with fitz.open(stream=_packet(),filetype="pdf") as source:
        if len(source)!=13:raise ValueError("KP2027 cover count changed")
        doc.insert_pdf(source,from_page=idx,to_page=idx)
    p=doc[0]
    if logo:p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),stream=logo,keep_proportion=True)
    _fill(p,(65,149,p.rect.width-65,181),school,20,"center")
    _fill(p,(348,406,607,433),teacher,12,"left")


def _pdf(raw,key,fields):
    import fitz
    from html import escape
    with fitz.open(stream=raw,filetype="pdf") as src,fitz.open() as out:
        p=src[0]
        if p.get_links() or p.rotation or p.first_annot or p.first_widget or src.embfile_count():
            raise ValueError("Unsafe KP2027 first page")
        notes=[b[4].strip() for b in p.get_text("blocks")
               if b[4].lstrip().startswith(("Kumpulan A •","Rujukan:"))]
        if len(notes)!=2:raise ValueError("KP2027 coverage notes missing")
        _front(out,key,fields)
        out.insert_pdf(src,from_page=1)
        p=out.new_page(width=out[0].rect.width,height=out[0].rect.height)
        html="<h2>Catatan dan rujukan asal</h2>"+"".join("<p>"+escape(s)+"</p>" for s in notes)
        if p.insert_htmlbox(fitz.Rect(45,45,p.rect.width-45,p.rect.height-45),html,css="body{font-family:sans-serif;font-size:11pt}")[0]<0:
            raise ValueError("KP2027 appendix overflow")
        toc=src.get_toc(simple=False)
        if toc:out.set_toc(toc)
        out.set_metadata(src.metadata)
        return out.tobytes(garbage=4,deflate=True)


def _word(raw,key,fields):
    import fitz
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt
    from web.rpt_sjk_approved_cover_20261208 import _floating

    with fitz.open() as out:
        _front(out,key,fields)
        png=out[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    d=Document(BytesIO(raw));b=d._element.body;orig=list(b);body=[n.xml for n in orig[15:-1]]
    if len(orig)<19 or not orig[14].xpath('.//w:br[@w:type="page"]'):
        raise ValueError("KP2027 cover boundary missing")
    notes=[deepcopy(orig[i]) for i in (12,13)]
    if not "".join(notes[0].xpath(".//w:t/text()")).startswith("Kumpulan A") or not "".join(notes[1].xpath(".//w:t/text()")).startswith("Rujukan:"):
        raise ValueError("KP2027 appendix sources changed")
    pic=_floating(d,png);marker=orig[14];sect=d.sections[0]._sectPr
    if any("Reference" in x.tag for x in sect):
        copy=deepcopy(sect)
        for x in list(copy):
            if any(v in x.tag for v in ("Reference","titlePg","pgBorders")):copy.remove(x)
        for x in list(sect):
            if x.tag==qn("w:titlePg"):sect.remove(x)
        for x in list(marker):marker.remove(x)
        marker.get_or_add_pPr().append(copy)
    b.insert(b.index(marker),pic)
    for x in orig[:14]:b.remove(x)
    title=d.add_paragraph();title.paragraph_format.page_break_before=True
    r=title.add_run("Catatan dan rujukan asal");r.bold=True;r.font.size=Pt(14)
    for x in notes:b.insert(len(b)-1,x)
    if [n.xml for n in orig[15:-1]]!=body:raise ValueError("KP2027 teaching XML changed")
    output=BytesIO();d.save(output);return output.getvalue()


def replace(raw,key,fmt,account,paid):
    if os.environ.get(FLAG)!="1" or key not in ENTRIES or sha256(raw).hexdigest()!=ENTRIES[key][1].get(fmt):
        return None
    try:
        from web.kp2027_year1_rpt_personalize import _identity_fields
        identity={}
        cfg=None
        if paid:
            from web_v1_telegram_auth_routes import _config
            from web.rpt_school_cover import school_identity
            cfg=_config()
            if not cfg or cfg.get("account_backend")!="supabase":return None
            identity=school_identity(cfg,account["telegram_user_id"],allow_teacher_only=True) or {}
        fields=_identity_fields(identity)
        if key in ("bahasa_melayu","matematik","alam_dan_manusia"):
            try:
                from web.rpt_kp2027_core_transisi import document as transition_document
                if cfg is None:
                    from web_v1_telegram_auth_routes import _config
                    cfg=_config()
                updated=transition_document(cfg,key,fmt,fields)
            except Exception:
                updated=None
            if updated is not None:
                return updated,bool(fields[0] or fields[1] or fields[3])
        from web.rpt_kp27_existing_tidy import document as tidy_document
        try:
            data=tidy_document(key,fmt,fields)
        except Exception:
            _LOG.warning("KP2027 tidy RPT unavailable; retaining approved edition")
            data=None
        if data is None:
            data=_pdf(raw,key,fields) if fmt=="pdf" else _word(raw,key,fields)
        return data,bool(fields[0] or fields[1] or fields[3])
    except Exception:
        _LOG.warning("Approved KP2027 cover unavailable; retaining existing download")
        return None


TEXTBOOK_FLAG="CIKGULAJU_RPT_KP_TEXTBOOK_APPROVED_COVER"
TEXTBOOK={
    # Index, old first-page Word break, format, subject marker, expected baseline pages.
    "english_v2":(7,11,"before","ENGLISH  •  YEAR 1",16),
    "english_sjk":(8,11,"before","ENGLISH SJK  •  YEAR 1",16),
    "math_sjkc":(9,11,"break","MATEMATIK SJKC",14),
    "pj_sjkc":(10,11,"break","PENDIDIKAN JASMANI SJKC",13),
    "moral_sjkc":(11,12,"break","PENDIDIKAN MORAL SJKC",13),
    "alam_sjkc":(12,11,"break","ALAM DAN MANUSIA SJKC",12),
}


def replace_textbook_pair(word,pdf,key,identity):
    """Overlay the approved cover after the existing native body and validation."""
    if os.environ.get(TEXTBOOK_FLAG)!="1" or key not in TEXTBOOK:
        return word,pdf
    try:
        import fitz
        from html import escape
        from docx import Document
        from docx.oxml.ns import qn
        from docx.shared import Pt
        from web.kp2027_year1_rpt_personalize import _identity_fields
        from web.rpt_sjk_approved_cover_20261208 import _floating

        _,i,kind,marker,expected=TEXTBOOK[key]
        d=Document(BytesIO(word));b=d._element.body;orig=list(b);anchor=orig[i]
        if marker not in " ".join(orig[2].xpath(".//w:t/text()")):
            raise ValueError("Unexpected native KP2027 subject")
        if kind=="before" and not anchor.xpath("./w:pPr/w:pageBreakBefore"):
            raise ValueError("KP2027 textbook cover boundary changed")
        if kind=="break" and not anchor.xpath('.//w:br[@w:type="page"]'):
            raise ValueError("KP2027 textbook page break changed")
        notes=[deepcopy(n) for n in orig[:i] if (
            (t:="".join(n.xpath(".//w:t/text()")).strip()) and (
                (t[0].isdigit() and "PdP" in t) or t=="SEMAKAN PELAKSANAAN"))]
        if kind=="break" and len(notes)!=2:
            raise ValueError("KP2027 textbook original notes missing")
        fields=_identity_fields(identity or {})
        with fitz.open(stream=pdf,filetype="pdf") as src,fitz.open() as out:
            first=src[0]
            if len(src)!=expected or first.rotation or first.get_links() or first.first_widget or first.first_annot or src.get_toc() or src.embfile_count():
                raise ValueError("Unexpected KP2027 textbook PDF source")
            front_text=" ".join(first.get_text().split())
            for note in notes:
                if " ".join("".join(note.xpath(".//w:t/text()")).split()) not in front_text:
                    raise ValueError("KP2027 textbook baseline Word/PDF notes differ")
            if " ".join(marker.split()) not in front_text:
                raise ValueError("KP2027 textbook PDF subject differs")
            _front(out,key,fields)
            png=out[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
            out.insert_pdf(src,from_page=1)
            if notes:
                p=out.new_page(width=out[0].rect.width,height=out[0].rect.height)
                html="<h2>Catatan dan rujukan asal</h2>"+"".join("<p>"+escape("".join(n.xpath(".//w:t/text()")))+"</p>" for n in notes)
                if p.insert_htmlbox(fitz.Rect(45,45,p.rect.width-45,p.rect.height-45),html,css="body{font-family:sans-serif;font-size:11pt}")[0]<0:
                    raise ValueError("KP2027 textbook notes overflow")
            out.set_metadata(src.metadata)
            new_pdf=out.tobytes(garbage=4,deflate=True)
        unchanged=orig[i+(kind=="break"):-1];body=[n.xml for n in unchanged]
        pic=_floating(d,png);sect=d.sections[0]._sectPr
        if kind=="before" or any("Reference" in x.tag for x in sect):
            blank=deepcopy(sect)
            for x in list(blank):
                if any(v in x.tag for v in ("Reference","titlePg","pgBorders")):blank.remove(x)
            for x in list(sect):
                if x.tag==qn("w:titlePg"):sect.remove(x)
            boundary=d.add_paragraph()._p
            boundary.get_or_add_pPr().append(blank)
            b.insert(b.index(anchor),boundary);b.insert(b.index(boundary),pic)
            if kind=="break":b.remove(anchor)
        else:
            b.insert(b.index(anchor),pic)
        for n in orig[:i]:b.remove(n)
        if notes:
            p=d.add_paragraph();p.paragraph_format.page_break_before=True
            r=p.add_run("Catatan dan rujukan asal");r.bold=True;r.font.size=Pt(14)
            for n in notes:b.insert(len(b)-1,n)
        if [n.xml for n in unchanged]!=body:
            raise ValueError("KP2027 textbook body changed")
        sink=BytesIO();d.save(sink)
        return sink.getvalue(),new_pdf
    except Exception:
        _LOG.warning("Approved KP2027 textbook cover unavailable; preserving existing download")
        return word,pdf
