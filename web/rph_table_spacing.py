"""Keep only the RPH title and lesson tables, with even section gaps."""
from io import BytesIO
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.shared import Pt

_TITLES={"rancangan pengajaran harian","daily lesson plan",
         "خطة الدرس اليومية","رانچڠن ڤڠاجرن هارين"}

def only_title_and_tables(raw, *, title_only=True, header_gap=True):
    d=Document(BytesIO(raw))
    body=d.element.body
    tables=body.findall(qn("w:tbl"))
    if len(tables) not in (3,4):
        raise ValueError("Templat RPH tidak sepadan")
    titles=[node for node in body.findall(qn("w:p"))
        if " ".join(Paragraph(node,d).text.split()).casefold() in _TITLES]
    if len(titles)!=1 or list(body).index(titles[0])>list(body).index(tables[0]):
        raise ValueError("Tajuk Rancangan Pengajaran Harian tidak sepadan")
    for node in list(body.findall(qn("w:p"))):
        if node is titles[0]:
            continue
        if title_only or not Paragraph(node,d).text.strip():
            body.remove(node)
    for idx,table in enumerate(tables[1:],1):
        if idx==1 and len(tables)==4 and not header_gap:
            continue
        gap=OxmlElement("w:p")
        table.addprevious(gap)
        p=Paragraph(gap,d)
        p.paragraph_format.space_before=Pt(0)
        p.paragraph_format.space_after=Pt(0)
        p.paragraph_format.line_spacing=Pt(5)
        p.add_run(" ").font.size=Pt(5)
    if title_only:
        for rel in d.part.rels.values():
            if rel.is_external or not rel.reltype.endswith(("/header","/footer")):
                continue
            root=rel.target_part.element
            for element in list(root):
                root.remove(element)
            root.append(OxmlElement("w:p"))
    out=BytesIO()
    d.save(out)
    return out.getvalue()


RPH_LINE_SPACING = 1.5


def apply_rph_line_spacing(raw: bytes, *, line_spacing: float = RPH_LINE_SPACING,
                           max_body_v_padding_pt=None, page_vertical_margins_pt=None) -> bytes:
    """Preserve table geometry, fonts, language, paragraphs and the section gaps."""
    doc = Document(BytesIO(raw))
    tables = doc.element.body.findall(qn("w:tbl"))
    if len(tables) not in (3, 4):
        raise ValueError("Templat RPH tidak sepadan")
    for table in tables:
        for element in table.iter(qn("w:p")):
            if not any((node.text or "").strip() for node in element.iter(qn("w:t"))):
                continue
            spacing = element.get_or_add_pPr().get_or_add_spacing()
            spacing.set(qn("w:line"), str(round(line_spacing * 240)))
            spacing.set(qn("w:lineRule"), "auto")
    if max_body_v_padding_pt is not None:
        cap = round(max_body_v_padding_pt * 20)
        for table in tables[1:]:
            for margin in table.xpath(".//w:tcMar/w:top | .//w:tcMar/w:bottom"):
                if margin.get(qn("w:type")) == "dxa":
                    margin.set(qn("w:w"), str(min(cap, int(margin.get(qn("w:w"))))))
    if page_vertical_margins_pt is not None:
        top, bottom = page_vertical_margins_pt
        for section in doc.sections:
            section.top_margin = Pt(top)
            section.bottom_margin = Pt(bottom)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()
