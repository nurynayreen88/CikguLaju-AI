"""CikguLaju house typography for editable Word masters, before PDF conversion.

Core lesson text and box fills stay intact; do not apply to artwork, RPT or
independently rendered PDFs. Existing template-specific RTL and fonts remain.
"""
import os

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BODY=19
TITLE=26
TOPIC=23
NOTE=17
FLAG="CIKGULAJU_RPH_BLACK_TYPE_ENABLED"
_MAINS={"rancangan pengajaran harian", "daily lesson plan", "خطة الدرس اليومية", "رانچڠن ڤڠاجرن هارين"}
_NOTES={"refleksi","reflection","ريفليکسي", "التأمل"}


def _element(parent,name):
    node=parent.find(qn("w:"+name))
    if node is None:
        node=OxmlElement('w:'+name)
        parent.append(node)
    return node


def _ptext(p):
    return " ".join("".join(p.xpath(".//w:t/text()")).split())


def _half_size(p, run, footer):
    name=_ptext(p).casefold()
    if name in _MAINS:
        return TITLE
    if footer or (name in _NOTES):
        return NOTE
    cell=p.xpath("ancestor::w:tc[1]")
    if cell:
        parent=cell[0].getparent()
        first=parent.find(qn("w:tc"))
        if first is not None and _ptext(first).casefold() in _NOTES:
            return NOTE
    if run.xpath('w:rPr/w:sz[@w:val="23" or @w:val="26"]') and len(name)<=90 and name:
        return TOPIC
    return BODY


def apply(document):
    """Preserve all text/content and geometry; set explicit black and role sizes."""
    if os.getenv(FLAG, "1") != "1":
        return document
    parts=[(document.element,False)]
    for rel in document.part.rels.values():
        if rel.reltype.endswith(("/header","/footer")) and not rel.is_external:
            parts.append((rel.target_part.element,rel.reltype.endswith("/footer")))
    for root,footer in parts:
        for p in root.xpath(".//w:p"):
            for r in p.xpath("./w:r[w:t or w:instrText or w:fldChar] | ./w:hyperlink/w:r[w:t] | ./w:fldSimple/w:r[w:t]"):
                if not r.xpath("./w:t[string-length(normalize-space(.))>0] | ./w:fldSimple | ./w:instrText"):
                    continue
                ppr=r.get_or_add_rPr()
                color=_element(ppr,'color')
                color.attrib.clear()
                color.set(qn('w:val'),'000000')
                size=str(_half_size(p,r,footer))
                for key in ('sz','szCs'):
                    _element(ppr,key).set(qn('w:val'),size)
    return document

def normalize_word_master(raw):
    """Apply type to a source Word master before it supplies either format."""
    if os.getenv(FLAG, "1") != "1":
        return raw
    from io import BytesIO
    from docx import Document
    doc=Document(BytesIO(raw))
    fixed=BytesIO()
    apply(doc)
    doc.save(fixed)
    return fixed.getvalue()
