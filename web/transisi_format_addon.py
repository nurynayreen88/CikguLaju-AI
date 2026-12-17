"""Add alternate print/edit formats without replacing the protected Transisi ZIP."""
from copy import deepcopy
from io import BytesIO
import logging
from pathlib import PurePosixPath
import re
import shutil
from tempfile import SpooledTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile

BOOK = "Modul-Murid-Transisi-Tahun-1-SK.pdf"
COMBINED = "RPH-Transisi-Tahun-1-SK-133-RPH-Satu-Fail.docx"
WEEKLY = "RPH-Transisi-Tahun-1-SK-Minggu-{}.docx"
WORD_DIR = "RPH satu-satu/"
SHEET_DIR = "Lembaran satu-satu/"
WORD_XML = "word/document.xml"
REL_PARTS = ("word/styles.xml","word/numbering.xml","word/settings.xml",
             "word/_rels/document.xml.rels","word/theme/theme1.xml")
CODES = {"Alam dan Manusia":"AM","Bahasa Arab":"BA","Bahasa Inggeris":"BI",
         "Bahasa Melayu":"BM","Matematik":"MT","Pendidikan Islam":"PI",
         "Pendidikan Moral":"PM","Pendidikan Jasmani":"PJ",
         "Kesihatan Diri":"KD","Kesihatan diri":"KD","Kesihatan diri • sokongan":"KD"}
META = re.compile(r"^Subjek\s*:\s*([^\n]+)\nTahun\s*:\s*[^\n]+\nTajuk\s*:\s*([^\n]+)\n"
                  r"[^\n]*PdP\s*(\d+)\nModul murid\s*:\s*hlm\.\s*(\d+)")
MAX_OUTPUT = 185 * 1024 * 1024


def _source(archive, filename, maximum):
    infos = [i for i in archive.infolist() if PurePosixPath(i.filename).name == filename]
    if len(infos) != 1 or not 0 < infos[0].file_size <= maximum:
        raise ValueError("Unexpected Transisi source entry")
    return archive.read(infos[0])


def _word(source, xml):
    out = BytesIO()
    with ZipFile(BytesIO(source)) as old, ZipFile(out, "w", ZIP_DEFLATED, compresslevel=3) as new:
        if sum(i.file_size for i in old.infolist()) > 5_000_000:
            raise ValueError("Unexpected Word master size")
        for i in old.infolist():
            new.writestr(i.filename, xml if i.filename == WORD_XML else old.read(i))
    return out.getvalue()


def add_to_archive(archive):
    import fitz
    from docx import Document
    from docx.oxml.ns import qn
    from lxml import etree

    if any(name == COMBINED or name.startswith((WORD_DIR,SHEET_DIR)) for name in archive.namelist()):
        raise ValueError("Transisi options already exist")
    weekly = [_source(archive,WEEKLY.format(w),1_000_000) for w in range(1,5)]
    pdf = _source(archive,BOOK,65_000_000)
    docs = [Document(BytesIO(raw)) for raw in weekly]
    with ZipFile(BytesIO(weekly[0])) as z:
        pins = {n:z.read(n) for n in REL_PARTS}
    master = deepcopy(docs[0]._element)
    body = master.body
    seen_codes,seen_pages = set(),set()
    lessons = []
    with fitz.open(stream=pdf,filetype="pdf") as sheets:
        toc = [(p,t) for level,t,p in sheets.get_toc() if level==3]
        toc_pages = [p for p,_ in toc]
        toc_titles = dict(toc)
        if len(toc_pages)!=133 or len(set(toc_pages))!=133:
            raise ValueError("Unexpected Transisi book index")
        for week,(doc,raw) in enumerate(zip(docs,weekly),1):
            db = doc._element.body
            with ZipFile(BytesIO(raw)) as z:
                if any(z.read(n)!=value for n,value in pins.items()):
                    raise ValueError("Different Word templates")
            if db.sectPr.xml!=body.sectPr.xml:
                raise ValueError("Different page setup")
            parts = list(db)[:-1]
            if any(p.xpath(".//@r:id | .//@r:embed | .//@r:link") for p in parts):
                raise ValueError("Unsupported Word relationship")
            breaks=[p for p in parts if p.xpath(".//w:br[@w:type='page']")]
            if not breaks:
                raise ValueError("Missing lesson break")
            if week>1:
                body.insert_element_before(deepcopy(breaks[0]),"w:sectPr")
                for part in parts:
                    body.insert_element_before(deepcopy(part),"w:sectPr")
            tbls = {t._tbl:t for t in doc.tables}
            for i,elem in enumerate(parts):
                if elem.tag!=qn("w:tbl") or "Modul murid" not in tbls[elem].cell(0,0).text:
                    continue
                match=META.match(tbls[elem].cell(0,0).text)
                if not match or i<1 or "".join(parts[i-1].xpath(".//w:t/text()"))!="Rancangan Pengajaran Harian":
                    raise ValueError("Unexpected lesson header")
                subject,title,pdp,pg=match.groups()
                n=int(pg)
                code=f"M{week}-{CODES[subject]}-{int(pdp):02d}"
                if code in seen_codes or n in seen_pages or n not in toc_pages:
                    raise ValueError("Duplicate or unmatched lesson")
                norm=lambda x: " ".join(re.findall(r"\w+",x.casefold()))
                if norm(title) not in norm(toc_titles[n]) and norm(title) not in norm(sheets[n-1].get_text()):
                    raise ValueError("Word and pupil worksheet disagree")
                seen_codes.add(code);seen_pages.add(n)
                tidy=re.sub(r"[^\w]+","-",subject).strip("-")
                name=f"{WORD_DIR}RPH-Transisi-SK-{tidy}-{code}.docx"
                lessons.append((raw,doc,parts[i-1],elem,n,code,name))
        if len(lessons)!=133 or seen_pages!=set(toc_pages):
            raise ValueError("Incomplete Transisi formats")
        archive.writestr(COMBINED,_word(weekly[0],etree.tostring(master)),compress_type=ZIP_STORED)
        for raw,doc,heading,elem,n,code,name in lessons:
            copy=deepcopy(doc._element)
            for x in list(copy.body)[:-1]:copy.body.remove(x)
            for x in (heading,elem):copy.body.insert_element_before(deepcopy(x),"w:sectPr")
            archive.writestr(name,_word(raw,etree.tostring(copy)),compress_type=ZIP_STORED)
            with fitz.open() as selected:
                selected.insert_pdf(sheets,from_page=n-1,to_page=n-1,links=False)
                page=selected.tobytes(deflate=True,garbage=4)
            archive.writestr(f"{SHEET_DIR}Lembaran-Transisi-SK-{code}.pdf",page,compress_type=ZIP_DEFLATED,compresslevel=2)
            if archive.fp.tell()>MAX_OUTPUT:
                raise ValueError("Transisi delivery too large")


def append_formats(original, original_size):
    """Atomic copy. Never disrupt access to verified originals if expansion fails."""
    target = None
    try:
        target=SpooledTemporaryFile(max_size=1024*1024,mode="w+b")
        original.seek(0)
        shutil.copyfileobj(original,target,length=512*1024)
        if target.tell()!=original_size:
            raise ValueError("Unexpected original ZIP size")
        with ZipFile(target,"a") as archive:
            add_to_archive(archive)
        size=target.seek(0,2)
        if size>MAX_OUTPUT:
            raise ValueError("Transisi expanded ZIP too large")
        target.seek(0)
    except (OSError,ValueError,KeyError,TypeError,BadZipFile,IndexError,RuntimeError,ImportError):
        if target is not None:
            target.close()
        original.seek(0)
        logging.getLogger(__name__).warning("Transisi alternate formats not appended; original served")
        return original,original_size
    original.close()
    return target,size
