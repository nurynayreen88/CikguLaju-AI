"""Personalize a downloaded Transisi RPH without modifying the shared masters."""
import re
import unicodedata
from datetime import date
from io import BytesIO

KEYS = frozenset(("class_name", "date", "start", "end", "students"))
CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
LABELS = ("Kelas:", "Tarikh:", "Masa:", "Bil. murid:")


def validate(payload):
    if not isinstance(payload, dict) or set(payload) != KEYS:
        raise ValueError("Maklumat kelas tidak lengkap.")
    if any(not isinstance(payload[key], str) for key in KEYS):
        raise ValueError("Maklumat kelas tidak sah.")
    cls, dt, a, b, count = (payload[k].strip() for k in
                            ("class_name", "date", "start", "end", "students"))
    if len(cls) > 40 or any(
        not (c.isalnum() or c in " _.-/()" or unicodedata.category(c).startswith("M"))
        for c in cls
    ):
        raise ValueError("Nama kelas tidak sah.")
    if dt:
        if not re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", dt):
            raise ValueError("Tarikh tidak sah.")
        dt = date.fromisoformat(dt)
        if not 2025 <= dt.year <= 2031:
            raise ValueError("Tarikh di luar julat.")
        dt = dt.strftime("%d/%m/%Y")
    if (a or b) and (not (CLOCK.fullmatch(a) and CLOCK.fullmatch(b)) or a >= b):
        raise ValueError("Isi waktu mula dan tamat yang sah.")
    if count and (not re.fullmatch(r"[1-9][0-9]{0,2}", count) or int(count) > 200):
        raise ValueError("Bilangan murid tidak sah.")
    return dict(zip(LABELS, (cls, dt, f"{a} - {b}" if a else "", count)))


def _aligned_word(raw, fields):
    from docx import Document
    from docx.opc.exceptions import PackageNotFoundError

    try:
        doc=Document(BytesIO(raw))
        cells=doc.tables[0].rows[0].cells
    except (PackageNotFoundError, IndexError, ValueError, KeyError):
        return None
    if len(cells)<2 or cells[0]._tc is cells[-1]._tc:
        return None
    left,right=cells[0].paragraphs,cells[-1].paragraphs
    if (len(left)!=5 or len(right)!=5 or right[0].text!="Maklumat Kelas"
            or not left[0].text.startswith("Subjek\t:")
            or not left[1].text.startswith("Tahun\t:")):
        return None
    labels=("Kelas","Tarikh","Masa","Bil. Murid")
    for p,label in zip(right[1:],labels,strict=True):
        if p.text!=label+"\t:" or len(p.runs)!=1:
            raise ValueError("Ruang maklumat kelas tidak sepadan dengan templat.")
    if not any(fields.values()):
        return raw
    for p,label,key in zip(right[1:],labels,LABELS,strict=True):
        if fields[key]:
            p.runs[0].text=label+"\t: "+fields[key]
    out=BytesIO();doc.save(out)
    return out.getvalue()


def word(raw, fields):
    """Fill only the four known Word text slots on either verified layout."""
    aligned=_aligned_word(raw,fields)
    if aligned is not None:
        return aligned
    from xml.sax.saxutils import escape, unescape
    from zipfile import ZipFile

    label_pattern = r"Kelas:|Tarikh:|Masa:|Bil(?:\.|angan)\s*murid:"
    alternatives = re.compile(rf"(?P<label>{label_pattern})\s*(?P<blank>_{{2,}})", re.I)
    single = re.compile(label_pattern,re.I)
    text_node = re.compile(r'(<w:t(?:\s[^>]*)?>)([^<]*)(</w:t>)')
    cell = re.compile(r'<w:tc(?:\s[^>]*)?>.*?</w:tc>',re.S)
    seen=set()

    def canonical(label):
        folded=" ".join(label.casefold().split())
        return LABELS[-1] if folded.startswith("bil") else folded.capitalize()

    def register(label):
        key=canonical(label)
        if key in seen:
            raise ValueError("Ruang maklumat kelas berganda.")
        seen.add(key)
        return key

    def replace_cell(entry):
        portion=entry.group(0)
        meta=any(unescape(node.group(2)).strip().casefold() in
                 ("maklumat kelas","maklumat pdp") for node in text_node.finditer(portion))
        def change(node):
            value=unescape(node.group(2))
            clean=value.strip()
            if meta and single.fullmatch(clean):
                chosen=fields[register(clean)]
                revised=value+" "+chosen if chosen else value
            else:
                def substitute(match):
                    key=register(match.group("label"))
                    chosen=fields[key]
                    return (match.group("label")+" "+chosen) if chosen else match.group(0)
                revised=alternatives.sub(substitute,value)
            if revised==value:
                return node.group(0)
            if fields["Kelas:"] and len(revised)>48 and "Kelas:" in revised and "Tarikh:" in revised:
                parts=re.split(r" +(?=Tarikh:)",revised,maxsplit=1)
                if len(parts)==2:
                    return node.group(1)+escape(parts[0])+node.group(3)+"<w:br/>"+node.group(1)+escape(parts[1])+node.group(3)
            return node.group(1)+escape(revised)+node.group(3)
        return text_node.sub(change,portion)

    buf=BytesIO()
    with ZipFile(BytesIO(raw)) as archive:
        info=archive.getinfo("word/document.xml")
        if info.file_size>2_000_000:
            raise ValueError("Templat RPH terlalu besar.")
        xml=archive.read(info).decode("utf-8")
        first_table=re.search(r'<w:tbl(?:\s[^>]*)?>.*?</w:tbl>',xml,re.S)
        if not first_table:
            raise ValueError("Ruang maklumat kelas tidak sepadan dengan templat.")
        replacement=cell.sub(replace_cell,first_table.group(0))
        if seen!=set(LABELS):
            raise ValueError("Ruang maklumat kelas tidak sepadan dengan templat.")
        if replacement==first_table.group(0):
            return raw
        xml=xml[:first_table.start()]+replacement+xml[first_table.end():]
        with ZipFile(buf,"w") as out:
            for member in archive.infolist():
                out.writestr(member,xml.encode("utf-8") if member.filename==info.filename else archive.read(member))
    return buf.getvalue()


def pdf(custom_word, fields, converter=None):
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter = convert
    import fitz

    result = converter(custom_word, 1, timeout=22)
    with fitz.open(stream=result, filetype="pdf") as doc:
        if len(doc) != 1:
            raise ValueError("RPH Transisi bukan satu muka.")
        page = doc[0]
        if abs(page.rect.width - 595.28) > 2 or abs(page.rect.height - 841.89) > 2:
            raise ValueError("RPH Transisi bukan A4.")
        content = " ".join(page.get_text().split())
        if not all(" ".join(v.split()) in content for v in fields.values() if v):
            raise ValueError("Maklumat kelas tidak dapat disahkan dalam PDF.")
    return result
