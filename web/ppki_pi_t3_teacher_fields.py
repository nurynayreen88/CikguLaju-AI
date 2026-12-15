"""Fill reserved class and reflection fields in an immutable Pendidikan Islam T3 Jawi source."""
from datetime import datetime
from io import BytesIO
from xml.dom import Node, minidom
from zipfile import ZipFile
from unicodedata import category, normalize

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML="http://www.w3.org/XML/1998/namespace"
LABELS=("Kelas", "Tarikh", "Hari", "Masa", "Bil. Murid")
JAWI=("کلس:","تاريخ:","هاري:","ماس:","بيلڠن موريد:")
JAWI_DAYS=("اثنين","ثلاثاء","رابو","خميس","جمعة","سبتو","احد")
DAYS=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")


def children(node,kind):
    return [e for e in node.childNodes if e.nodeType==Node.ELEMENT_NODE
            and e.namespaceURI==W and e.localName==kind]


def text(element):
    if element.nodeType in (Node.TEXT_NODE,Node.CDATA_SECTION_NODE):
        return element.nodeValue
    if element.nodeType==Node.ELEMENT_NODE and element.namespaceURI==W and element.localName in ("pPr","rPr","tcPr","trPr","tblPr","tblGrid"):
        return ""
    if element.nodeType==Node.ELEMENT_NODE and element.namespaceURI==W and element.localName in ("tab","br"):
        return "\t" if element.localName=="tab" else "\n"
    return "".join(text(c) for c in element.childNodes)


def fill_word(source, values):
    buffer=BytesIO()
    with ZipFile(BytesIO(source)) as original:
        part="word/document.xml"
        raw=original.read(part)
        if b"<!DOCTYPE" in raw.upper() or len(raw)>500_000:
            raise ValueError("Struktur XML tidak dibenarkan.")
        doc=minidom.parseString(raw)
        body=doc.getElementsByTagNameNS(W,"body")[0]
        tables=children(body,"tbl")
        if len(tables)!=4 or len(children(tables[0],"tr"))!=1:
            raise ValueError("Susunan RPH Pendidikan Islam Tahun 3 berubah.")
        row=children(tables[0],"tr")[0]
        boxes=children(row,"tc")
        if len(boxes)!=2:
            raise ValueError("Kotak Maklumat Kelas tidak sepadan.")
        header=children(boxes[1],"p")
        if tuple(text(p) for p in header)!=("معلومت کلس",*JAWI):
            raise ValueError("Kotak Maklumat Kelas tidak sepadan.")
        values=dict(values)
        values["Hari:"]=JAWI_DAYS[datetime.strptime(values["Tarikh:"],"%d/%m/%Y").weekday()] if values["Tarikh:"] else ""
        for label,paragraph in zip(LABELS,header[1:],strict=True):
            runs=children(paragraph,"r")
            if len(runs)!=1:
                raise ValueError("Teks ruang Maklumat Kelas berubah.")
            if values[label+":"]:
                run=runs[0]
                appended=doc.createElementNS(W,f"{run.prefix}:t")
                appended.setAttributeNS(XML,"xml:space","preserve")
                appended.appendChild(doc.createTextNode(" "+values[label+":"]))
                run.appendChild(appended)
        if values.get("_reflection_mode")=="manual":
            cells=[cols[1] for table in tables for r in children(table,"tr")
                   if len(cols:=children(r,"tc"))==2 and text(cols[0]).strip()=="ريفليکسي"]
            if len(cells)!=1:
                raise ValueError("Kotak Refleksi tidak sepadan.")
            paragraphs=children(cells[0],"p")
            runs=children(paragraphs[0],"r")
            if len(runs)!=1 or not children(runs[0],"t"):
                raise ValueError("Teks kotak Refleksi tidak sepadan.")
            run=runs[0]
            for node in list(run.childNodes):
                if not (node.nodeType==Node.ELEMENT_NODE and node.namespaceURI==W and node.localName=="rPr"):
                    run.removeChild(node)
            for i,line in enumerate(values["_reflection"].splitlines()):
                if i:
                    run.appendChild(doc.createElementNS(W,f"{run.prefix}:br"))
                node=doc.createElementNS(W,f"{run.prefix}:t")
                node.setAttributeNS(XML,"xml:space","preserve")
                node.appendChild(doc.createTextNode(line))
                run.appendChild(node)
            for paragraph in paragraphs[1:]:
                cells[0].removeChild(paragraph)
        with ZipFile(buffer,"w") as output:
            for entry in original.infolist():
                output.writestr(entry,doc.toxml(encoding="utf-8") if entry.filename==part else original.read(entry))
    return buffer.getvalue()


def checked_pdf(word, values, converter=None):
    import fitz
    from web.rpt_word_master_remote import convert

    pdf=(converter or convert)(word,1,timeout=16)
    with fitz.open(stream=pdf,filetype="pdf") as result:
        if len(result)!=1 or abs(result[0].rect.width-595.28)>2 or abs(result[0].rect.height-841.89)>2:
            raise ValueError("Cetakan mesti satu halaman A4.")
        def compact(s):
            return "".join(c for c in normalize("NFKC",s) if not c.isspace() and category(c)!="Cf")
        text=compact(result[0].get_text())
        for key in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection"):
            value=values.get(key,"")
            if value and compact(value) not in text:
                raise ValueError("Butiran yang diisi tidak sepadan dalam PDF.")
    return pdf
