"""Compact the existing combined A/B schedules; never align by serial number."""
from collections import Counter
from itertools import groupby
import re
SUBJECTS=frozenset(("bahasa_melayu","matematik","alam_dan_manusia"))
_WEEK=re.compile(r"^M[0-9]{2}\s")
_SERIAL=re.compile(r"^PdP[ \t]+[0-9]{3}$")
def _strip_serial(s):
    return "\n".join(line for line in s.split("\n") if not _SERIAL.fullmatch(line.strip()))
def _week(s):return bool(_WEEK.match(s) or s.startswith("CUTI PERSEKOLAHAN"))

def _blocks(t):
    blocks=[]
    for r in list(t.rows)[1:]:
        label=r.cells[0].text.strip()
        if _week(label):
            blocks.append((label,[]))
            continue
        if not blocks or label not in ("KUMPULAN A","KUMPULAN B","A dan B"):
            raise ValueError("Unrecognized combined schedule row")
        blocks[-1][1].append(r)
    if sum(bool(_WEEK.match(label)) for label,_ in blocks)!=44:
        raise ValueError("Unexpected number of dated planning blocks")
    return blocks
def evidence(t):
    # One distinct calendar block per record, preserving texts beyond display IDs.
    output=[]
    for tag,rows in _blocks(t):
        ab=[]
        for g in ("A","B"):
            records=[]
            for r in rows:
                label=r.cells[0].text.strip()
                if label not in ("KUMPULAN "+g,"A dan B"):continue
                a=[c.text for c in r.cells[1:]]
                a[2]=_strip_serial(a[2])
                records.append(tuple(a))
            ab.append(tuple(records))
        output.append((tag,*ab))
    return tuple(output)

def format_table(t,set_cell):
    before=evidence(t)
    set_cell(t.rows[0].cells[0],"KUMPULAN")
    set_cell(t.rows[0].cells[2],"STANDARD KANDUNGAN DAN STANDARD PEMBELAJARAN")
    for _tag,rows in _blocks(t):
        a=[x for x in rows if x.cells[0].text.strip()=="KUMPULAN A"]
        b=[x for x in rows if x.cells[0].text.strip()=="KUMPULAN B"]
        for r in rows:
            focus=r.cells[3]
            removed=[p for p in focus.paragraphs if _SERIAL.fullmatch(p.text.strip())]
            for paragraph in removed:
                if len(focus.paragraphs)>1:paragraph._p.getparent().remove(paragraph._p)
                else:set_cell(focus,"")
        sig=lambda rr:[tuple(c.text for c in r.cells[1:]) for r in rr]
        if a and b and sig(a)==sig(b):
            for r in a:set_cell(r.cells[0],"A dan B")
            for r in b:r._tr.getparent().remove(r._tr)
        # Differing A/B allocations stay distinct inside the same week header.
    if evidence(t)!=before:
        raise ValueError("Weekly academic content or schedule changed")
