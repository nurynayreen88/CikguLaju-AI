"""Reflection normalization for verified ordinary Muzik SK Years 2–6."""
from copy import deepcopy
from io import BytesIO
import re


_YEARS = {"Pendidikan Muzik": range(2, 7), "Reka Bentuk dan Teknologi": range(4, 7)}


def normalize_auto_reflection(raw, year, subject="Pendidikan Muzik"):
    if type(year) is not int or year not in _YEARS.get(subject, ()):
        return raw
    from docx import Document
    from docx.opc.exceptions import PackageNotFoundError
    try:
        doc=Document(BytesIO(raw))
        tables=doc.tables
        if not tables:
            return raw
        header=tables[0].rows[0].cells[0]
        if len(header.paragraphs)!=4:
            return raw
        left=[p.text.strip() for p in header.paragraphs]
        if left[:2] not in ([subject,f"Tahun {year}"],["Subjek\t: "+subject,f"Tahun\t: {year}"]):
            return raw
        rows=[]
        for table in tables:
            rows.extend(row for row in table.rows if len(row.cells)>=2 and row.cells[0]._tc is not row.cells[-1]._tc)
        criteria=[r.cells[-1] for r in rows if r.cells[0].text.strip()=="Kriteria Kejayaan"]
        refs=[r.cells[-1] for r in rows if r.cells[0].text.strip()=="Refleksi"]
        if len(criteria)!=1 or len(refs)!=1:
            return raw
        c=" ".join(criteria[0].text.split())
        cell=refs[0]
        ps=cell.paragraphs
        if len(ps)!=2 or any(len(p.runs)!=1 or p._p.xpath('.//w:drawing|.//w:object|.//w:pict') for p in ps):
            return raw
        if not c.startswith("Murid ") or not 18<=len(c)<=245 or not re.match(r"^_+\s*/\s*_+\s+murid ",ps[0].text,re.I):
            return raw
        m=re.fullmatch(r"_+\s+murid belum menguasai\.\s*Susulan:\s*(.{5,220})",ps[1].text.strip(),re.I)
        if not m:
            return raw
        strings=["Kriteria kejayaan: "+c,
                 "Bilangan murid menguasai: ",
                 "Bilangan murid belum menguasai: ",
                 "Tindakan susulan: "+m[1]]
        # Reuse the existing footer typography and spacing without altering any other row.
        for _ in range(2):
            cell._tc.append(deepcopy(ps[-1]._p))
        for p,t in zip(cell.paragraphs,strings,strict=True):
            p.runs[0].text=t
        out=BytesIO()
        doc.save(out)
        return out.getvalue()
    except (PackageNotFoundError, ValueError, IndexError, KeyError):
        return raw


def format_music(asset, teacher, fmt, year):
    return _format(asset, teacher, fmt, year, "Pendidikan Muzik")


def format_rbt(asset, teacher, fmt, year):
    return _format(asset, teacher, fmt, year, "Reka Bentuk dan Teknologi")


def _format(asset, teacher, fmt, year, subject):
    """Retain the existing verified renderer whenever manual input is given."""
    from web.kssr_rbt_t4_reviewed import (
        _office_pdf, align_metadata, format_reviewed_document, personalize,
    )
    if teacher.get("reflection"):
        return format_reviewed_document(asset, teacher, fmt)
    raw = asset("docx")
    revised = normalize_auto_reflection(raw, year, subject)
    if revised is raw:
        return format_reviewed_document(asset, teacher, fmt)
    # Normalize after teacher fields only if they are populated, but prior to
    # header alignment. The retained canonical master has the source field names.
    # The native personalizer only touches the footer for a nonempty manual note.
    if any(teacher.values()):
        revised = personalize(revised, teacher)
    revised = align_metadata(revised)
    return BytesIO(revised if fmt == "word" else _office_pdf(revised))
