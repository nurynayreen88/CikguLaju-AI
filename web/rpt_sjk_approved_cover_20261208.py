"""Switch verified SJK/SJKT front pages without touching native teaching tables."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import logging
import os
from pathlib import Path

FLAG="CIKGULAJU_RPT_SJK_APPROVED_COVER"
_ASSET=Path(__file__).resolve().parents[1]/"rpt_2027"/"sjk_covers"/"rbt-2027.pdf"
_ASSET_SHA="3951027e7da6fdef2e4a5b3bc51730f5285b65b6a4e855e8d37f97fd8e76419b"
_LOG=logging.getLogger(__name__)
ENTRIES= \
{('sjkc', 'bahasa-cina', 2): (0,
                              'Bahasa Cina SJKC',
                              [(190, 258), (349, 442)],
                              {'pdf': 'c23636013e30f6e47135c0168aabd38dabb4d37b2da1e9bc38d4ee7d4e184782',
                               'docx': '7c0d26e846a85ee03f8bbb023dfea635886c995332868708f9dcf49f21490b7a'}),
 ('sjkc', 'bahasa-cina', 3): (1,
                              'Bahasa Cina SJKC',
                              [(190, 258), (349, 442)],
                              {'pdf': '8b01a1b306154ee12e37ae69a1fa997ceabdba14261231f79e3d3cef80c53410',
                               'docx': 'e7c7f049898a30ab7e468d0d2e7e47578ab0c7dd4b1d60880599b1b3e0a66189'}),
 ('sjkc', 'bahasa-cina', 4): (2,
                              'Bahasa Cina SJKC',
                              [(190, 258), (349, 442)],
                              {'pdf': 'e6172235354ddc728b8b5a07dd99c205dd6a29e9dd74dffcdf77607c33929439',
                               'docx': '0c86a888759149553822de131ac8e88042dc593ffad442e4ec9ac4af038eb137'}),
 ('sjkc', 'bahasa-cina', 5): (3,
                              'Bahasa Cina SJKC',
                              [(190, 258), (349, 442)],
                              {'pdf': '8f919c7c4f15147afc388c97f1e13ee9d0b904da7df393dffad293213c624d3d',
                               'docx': 'a100c96bf5332a02b9094e2d43617613ecb936fc44cb1f56db3134f9a175a3aa'}),
 ('sjkc', 'bahasa-cina', 6): (4,
                              'Bahasa Cina SJKC',
                              [(190, 258), (349, 442)],
                              {'pdf': '113eceb5ac1d20964f576f0ad2376d23c402a6b110fc685a63a80b51d8e0fefa',
                               'docx': 'db145c49cc374e28a68062e8a20c26a80c91bf747fbfa04855fa41133df83225'}),
 ('sjkc', 'bahasa-melayu', 2): (5,
                                'Bahasa Melayu SJK',
                                [(174, 201), (270, 369)],
                                {'pdf': '16144c797668740ade48cdd03e2424f6bbe08cf4c5043801faca547d74481fd7',
                                 'docx': 'be97024e5ff296309c75c39f191fbaf9d0e7667b5fc13e1cc25e9185d4d7564a'}),
 ('sjkc', 'bahasa-melayu', 3): (6,
                                'Bahasa Melayu SJK',
                                [(174, 201), (270, 369)],
                                {'pdf': '5ba1fe3d5bc136c3cbac3f89fe0ce9fd0517858fd293ece9dea8e9578d2ea363',
                                 'docx': '43db5847d1a952c3c49dc88be436125b1dab446d6ea156aec5c3dae12f8976d7'}),
 ('sjkc', 'bahasa-melayu', 4): (7,
                                'Bahasa Melayu SJK',
                                [(174, 201), (270, 369)],
                                {'pdf': '004517e70096d0df9047577cf3eaaf3c1fca0c620f3fd82df8dbc17238614227',
                                 'docx': 'eb19caf57d22da89fbda39c774127a19751fe90490d646a887c525f8032a34fc'}),
 ('sjkc', 'bahasa-melayu', 5): (8,
                                'Bahasa Melayu SJK',
                                [(174, 201), (270, 369)],
                                {'pdf': '446f001d49fc18592fb438819d7a8b7c5f8c745a75f05a3c485d9e3477469493',
                                 'docx': '10e4628873114c55189a44074fe9d0e009cddb179a19d0486679eda2564ad307'}),
 ('sjkc', 'bahasa-melayu', 6): (9,
                                'Bahasa Melayu SJK',
                                [(174, 201), (270, 369)],
                                {'pdf': '42add0a7b82c86e5c40351f209587cf28d0563a96fe99d323d9be2ae5f5caa20',
                                 'docx': '37b7d7144a962994f0817f5f9c97b09cbd0dd686461d77c0dbf9e426497f6f7d'}),
 ('sjkc', 'matematik', 2): (10,
                            'Matematik SJKC',
                            [(100, 253)],
                            {'pdf': '88bd715869b1da869ede456c1d3f8f6b60725782092cbe644a08406fac3207a8',
                             'docx': '0146dd5983df42d2b5f1058cd9541298c44dabd3d2856e9b308735f96a1f56ec'}),
 ('sjkc', 'matematik', 3): (11,
                            'Matematik SJKC',
                            [(112, 176), (205, 260)],
                            {'pdf': 'c51aec85dfa0aa7f57b72128152b51c14e189cdb4c276d7fe28d271009ca9e7b',
                             'docx': '7cbff05c40c83e3d7f6e46de4b061639bab4aed7e88eb95fa2a7d91eb562390d'}),
 ('sjkt', 'matematik', 2): (12,
                            'Matematik SJKT',
                            [(122, 195), (407, 460)],
                            {'pdf': 'c76fc55f783e203e76306d172c9817856fc621c02a2109ea8625977d7145c284',
                             'docx': '6a23d656053297ad3c9521bc9fef58c28cb6ff8653db0ced498b69ee53e55f31'}),
 ('sjkc', 'sains', 2): (13,
                        'Sains SJKC',
                        [(100, 253)],
                        {'pdf': 'aeb80d363c15dc1d07a2e7c1722792373a2e35be5d5aa0919fae6aa714fe7cf2',
                         'docx': '3138d2dabcce02d343a68bc0ff83bcf45ae69bfb6c18715a990c9491bdc7e1e5'}),
 ('sjkc', 'sains', 3): (14,
                        'Sains SJKC',
                        [(100, 253)],
                        {'pdf': '43a1c51f3575c7c31cab570cc9d86e6386f4f1f5fd633620ba0dd726b4b97a9d',
                         'docx': 'a151a176ae2c086b6c1364cb955e8b9d17eaf61c2afc2a97ebe82163bf0cbd80'}),
 ('sjkc', 'sains', 4): (15,
                        'Sains SJKC',
                        [(100, 253)],
                        {'pdf': 'b5985eb682f5cb7f77b562f9031e763e8191ac70041daf7e95bd7f5e51a5ff51',
                         'docx': '0335d27a39b4af91f3cfeb8a69d408b235f16b0ae772d8ef90b7b9c8bb0292df'}),
 ('sjkc', 'sains', 5): (16,
                        'Sains SJKC',
                        [(100, 253)],
                        {'pdf': '1c3a05d9eda61bf48243ce58df32beb680a170824aaf1838428982899249c9d5',
                         'docx': 'cc19e6f57de770d4b24a93c9915cc7fd6e6dacd06048f78e3d29eb1f993cae19'}),
 ('sjkc', 'sains', 6): (17,
                        'Sains SJKC',
                        [(100, 253)],
                        {'pdf': '2bc6bf79bee9382293d52e7090428bf82bdac4310e1fa39f381159fc7ca4764c',
                         'docx': '4696681bc9efae54ce3fb654aff967860a355c29be937596e2857993a880196b'})}


@lru_cache(maxsize=1)
def _packet():
    raw=_ASSET.read_bytes()
    if sha256(raw).hexdigest()!=_ASSET_SHA:
        raise ValueError("SJK cover checksum mismatch")
    return raw


def _front(doc,key,fields):
    import fitz
    from web.rpt_approved_cover_20261201 import _fill

    idx,label,_,_=ENTRIES[key]
    school,teacher,_,logo=fields
    with fitz.open(stream=_packet(),filetype="pdf") as parts:
        if len(parts)!=18:raise ValueError("SJK cover packet incomplete")
        doc.insert_pdf(parts,from_page=idx,to_page=idx)
    p=doc[0]
    if f"{label.upper()} TAHUN {key[-1]}" not in " ".join(p.get_text().split()):
        raise ValueError("SJK cover selection mismatch")
    if logo:p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),stream=logo,keep_proportion=True)
    _fill(p,(65,149,p.rect.width-65,181),school,20,"center")
    _fill(p,(348,406,607,433),teacher,12,"left")


def _pdf(raw,key,fields):
    import fitz

    _,_,strips,_=ENTRIES[key]
    with fitz.open(stream=raw,filetype="pdf") as src,fitz.open() as dst:
        page=src[0]
        if page.rotation or page.get_links() or page.first_annot or page.first_widget or src.embfile_count():
            raise ValueError("Unsupported SJK cover")
        _front(dst,key,fields)
        dst.insert_pdf(src,from_page=1)
        p=dst.new_page(width=page.rect.width,height=page.rect.height)
        p.insert_text((40,59),"Catatan dan rujukan daripada muka depan asal",fontname="hebo",fontsize=14,color=(.1,.21,.25))
        current_y=77
        for y0,y1 in strips:
            segment=fitz.Rect(30,y0,page.rect.width-30,y1)
            if not page.get_textbox(segment).strip():
                raise ValueError("SJK planning strip is missing")
            target=fitz.Rect(30,current_y,page.rect.width-30,current_y+segment.height)
            p.show_pdf_page(target,src,0,clip=segment,keep_proportion=True)
            current_y+=segment.height+10
        toc=src.get_toc(simple=False)
        if toc:
            for row in toc:
                if row[2]==1 and row[3].get("kind")==fitz.LINK_GOTO:
                    row[3]["page"]=0
                    row[3]["to"]=fitz.Point(0,0)
            dst.set_toc(toc)
        dst.set_metadata(src.metadata)
        if len(dst)!=len(src)+1:raise ValueError("SJK PDF body length changed")
        return dst.tobytes(garbage=4,deflate=True)


def _floating(d,png):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    p=d.add_paragraph()
    p.paragraph_format.line_spacing=Pt(1)
    p.paragraph_format.space_after=Pt(0)
    p.paragraph_format.space_before=Pt(0)
    inline=p.add_run().add_picture(BytesIO(png),width=Pt(841.8898),height=Pt(595.2756))._inline
    a=OxmlElement("wp:anchor")
    for k,v in {"distT":"0","distB":"0","distL":"0","distR":"0","simplePos":"0","relativeHeight":"2",
                "behindDoc":"0","locked":"0","layoutInCell":"0","allowOverlap":"1"}.items():a.set(k,v)
    pos=OxmlElement("wp:simplePos");pos.set("x","0");pos.set("y","0");a.append(pos)
    for axis in ("H","V"):
        pos=OxmlElement("wp:position"+axis);pos.set("relativeFrom","page")
        offset=OxmlElement("wp:posOffset");offset.text="0";pos.append(offset);a.append(pos)
    a.append(deepcopy(inline.find(qn("wp:extent"))));a.append(OxmlElement("wp:wrapNone"))
    for tag in ("wp:docPr","wp:cNvGraphicFramePr","a:graphic"):
        x=inline.find(qn(tag))
        if x is not None:a.append(deepcopy(x))
    inline.getparent().replace(inline,a)
    return p._p


def _word(raw,key,fields,*,expanded_bm=False):
    import fitz
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt

    school,slug,year=key
    if not expanded_bm and school=="sjkc" and slug=="bahasa-melayu" and year in (3,4,5,6) and os.environ.get("CIKGULAJU_RPT_SJK_BM_REPEAT_HEADERS")=="1":
        from web.rpt_sjk_word_header_repair import repair
        raw=repair(year,raw)
    with fitz.open() as front:
        _front(front,key,fields)
        image=front[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    d=Document(BytesIO(raw));b=d._element.body;original=list(b)
    if slug=="bahasa-cina":
        i,kind,notes=11,"before",[3,*range(6,11)]
    elif slug=="bahasa-melayu":
        i,kind=(9 if year<=3 else 11),"break";notes=range(5,i)
    elif school=="sjkt":
        i,kind,notes=10,"break",[2,8,9]
    elif slug=="matematik":
        i,kind,notes=(9,"break",[1,3,4,5]) if year==2 else (6,"break",[1,2,4,5])
    else:
        i,kind,notes=9,("break" if year==2 else "before"),[1,3,4,5]
    anchor=original[i]
    tail=original[i+(kind=="break"):-1]
    body=[e.xml for e in tail]
    saved=[deepcopy(original[n]) for n in notes]
    if not all(e.tag==qn("w:p") for e in saved):
        raise ValueError("SJK cover notes changed")
    pic=_floating(d,image)
    if kind=="before":
        sect=deepcopy(d.sections[0]._sectPr)
        for x in list(sect):
            if "Reference" in x.tag or x.tag==qn("w:titlePg"):sect.remove(x)
        if d.sections[0]._sectPr.find(qn("w:titlePg")) is not None:d.sections[0].different_first_page_header_footer=False
        marker=d.add_paragraph()._p
        marker.get_or_add_pPr().append(sect)
        b.insert(b.index(anchor),marker);b.insert(b.index(marker),pic)
    else:
        b.insert(b.index(anchor),pic)
    for e in original[:i]:b.remove(e)
    p=d.add_paragraph()
    p.paragraph_format.page_break_before=True
    r=p.add_run("Catatan dan rujukan daripada muka depan asal")
    r.bold=True;r.font.size=Pt(14)
    for e in saved:
        for x in e.xpath("./w:pPr/w:pageBreakBefore"):x.getparent().remove(x)
        b.insert(len(b)-1,e)
    if [e.xml for e in tail]!=body:raise ValueError("SJK Word teaching body changed")
    out=BytesIO();d.save(out)
    return out.getvalue()


def revised_download(raw,key,fmt,account,filename):
    if os.environ.get(FLAG)!="1" or key not in ENTRIES or sha256(raw).hexdigest()!=ENTRIES[key][3].get(fmt):
        return None
    try:
        from flask import send_file
        from web.rpt_school_cover import school_identity
        from web_v1_telegram_auth_routes import _config
        from web.kp2027_year1_rpt_personalize import _identity_fields

        cfg=_config()
        if not cfg or cfg.get("account_backend")!="supabase":
            return None
        identity=school_identity(cfg,account["telegram_user_id"],allow_teacher_only=True) or {}
        fields=_identity_fields(identity)
        expanded=False
        output=None
        if os.environ.get("CIKGULAJU_RPT_SJK_BM_EXPANDED","1")=="1" and key[:2]==("sjkc","bahasa-melayu"):
            try:
                from web.rpt_sjk_bm_expanded_20261209 import revised_pair
                source=_ASSET.parent.parent/"sjkc"/"bahasa_melayu"/f"RPT_2027_Bahasa_Melayu_SJK_Tahun_{key[-1]}.{fmt}"
                output=revised_pair(source,key,fmt,fields)
                expanded=True
            except Exception:
                _LOG.warning("Expanded SJK BM pair not verified; preserving the existing download")
        if output is None:
            output=_pdf(raw,key,fields) if fmt=="pdf" else _word(raw,key,fields)
        response=send_file(BytesIO(output),mimetype="application/pdf" if fmt=="pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",as_attachment=True,conditional=False,download_name=filename)
        response.headers["Cache-Control"]="private, no-store"
        if expanded:response.headers["X-RPT-BM-SJK-Layout"]="grouped-standards-v1"
        response.headers["X-RPT-Source-SHA256"]=sha256(output).hexdigest()
        response.headers["X-RPT-Original-Source-SHA256"]=ENTRIES[key][3][fmt]
        if fmt=="pdf":
            school,teacher,_,logo=fields
            response.headers["X-RPT-Personalization-Allowed"]="1"
            response.headers["X-RPT-Personalization-Mode"]="server-unified-v1"
            response.headers["X-RPT-Personalization-Applied"]="1" if school or teacher or logo else "0"
            response.headers["X-RPT-Has-School"]="1" if school else "0"
            response.headers["X-RPT-Has-Teacher"]="1" if teacher else "0"
            response.headers["X-RPT-Has-Logo"]="1" if logo else "0"
        return response
    except Exception:
        _LOG.warning("Approved SJK cover unavailable; preserving existing download")
        return None

