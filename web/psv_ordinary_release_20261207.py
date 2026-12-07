"""Reviewed KSSR SK PSV Web RPH. Independent of provisional Telegram plans."""
import csv
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import re

from web import psv_2027_rph_release_bridge as psv

SOURCE = "psv-sk-ordinary-reviewed"
FLAG = "CIKGULAJU_PSV_WEB_REVIEWED_ENABLED"
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("audits/psv_web_reviewed_release_20261207.json")
AUDIT = Path("rph_standalone/psv/audits/psv_individual_210_review_20261105.csv")
YEARS = (2, 4, 5)
_TIMES = (5, 15, 25, 10, 5)
_STAGE_NAMES = ("set induksi", "aktiviti 1", "aktiviti 2", "pbd", "penutup")
_DAY_NAMES = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")

def _rpt(year):
    return Path(f"rpt_2027/psv/RPT_PSV_Tahun_{year}_2027_DRAF.csv")

def _file(year, n):
    return Path(f"rph_standalone/psv/year{year}/lesson_{n:03d}.md")

def _digest(path):
    if not path.is_file() or path.is_symlink():
        return None
    return sha256(path.read_bytes()).hexdigest()

@lru_cache(maxsize=4)
def _reviewed(root):
    root = Path(root)
    data = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    if data["audit_sha256"] != _digest(root / AUDIT):
        return {}
    if data["standards_sha256"] != _digest(root / psv.STANDARD_DESCRIPTIONS):
        return {}
    with (root / AUDIT).open(encoding="utf-8-sig", newline="") as f:
        audit = list(csv.DictReader(f))
    ids = [(int(a["Tahun"]), int(a["PdP"])) for a in audit]
    if len(ids) != 210 or set(ids) != {(y,n) for y in range(2,7) for n in range(1,43)}:
        return {}
    records = {}
    for a in audit:
        y, n = int(a["Tahun"]), int(a["PdP"])
        if y not in YEARS or a["Kelulusan_terbit"] != "PASSED":
            continue
        evidence = a["Bukti_buku"]
        if (a["Fail_RPH"] != _file(y,n).as_posix() or a["Nota_semakan_terbuka"].strip()
                or not {"RPH_DIBACA", "BUKU_TEKS_VISUAL_SAH", "DSKP_SEMANTIC_PASSED"}.issubset(
                    a["Pemeriksaan_RPH_individu"].split(";"))
                or not evidence.startswith("BUKU_TEKS_VISUAL_SAH:") or "https://" not in evidence
                or "ms " not in evidence.lower()):
            continue
        records[y,n] = a
    wanted = {f"{y}/{n:03d}" for y,n in records}
    if len(wanted) != 126 or set(data["rph_sha256"]) != wanted:
        return {}
    if set(data["rpt_sha256"]) != {str(y) for y in YEARS}:
        return {}
    return data, records

def enabled():
    return os.environ.get(FLAG, "1") == "1"

def _print(value):
    return psv._print_source_text(psv._clean(value)).strip()

@lru_cache(maxsize=256)
def plan(year, n, root=ROOT):
    if type(year) is not int or year not in YEARS or type(n) is not int or n not in range(1,43):
        return None
    root = Path(root).resolve()
    try:
        verified = _reviewed(root)
        if not verified:
            return None
        data, audit = verified
        evidence = audit.get((year,n))
        path = root / _file(year,n)
        if not evidence or data["rpt_sha256"][str(year)] != _digest(root / _rpt(year)):
            return None
        if data["rph_sha256"][f"{year}/{n:03d}"] != _digest(path):
            return None
        candidate = psv.load_candidate(year,n,preview=True,root=root)
        if not candidate or (candidate["sk"],candidate["sp"]) != (evidence["SK"],evidence["SP"]):
            return None
        raw = path.read_text(encoding="utf-8")
        row = psv._rpt(year,str(root))[n-1]
        meta = {key.casefold(): value for key,value in psv.FIELD.findall(raw)}
        focus = str(row.get("Fokus") or evidence["Fokus_atau_aktiviti"]).strip()
        title = str(row.get("Tajuk karya cadangan") or row.get("Tajuk unit") or "").strip()
        book = str(evidence["Rujukan_BT_dalam_RPT"]).strip()
        steps = re.findall(r"(?m)^\*\*(?:Set induksi|Aktiviti [12]|Pengukuhan/Pentaksiran(?: PBD)?|Penutup)\s*"
                           r"\((\d+) minit\)([^*\n]*):\*\*", raw, re.I)
        if not steps or tuple(int(m[0]) for m in steps) != _TIMES or not all((title,focus,book)):
            return None
        candidate.update(
            title=_print(title), focus=_print(focus),
            unit=_print(meta.get("unit") or title),
            technique=_print(row.get("Teknik") or evidence["Teknik_atau_modul"]),
            book=book,
            stage_titles=(steps[1][1].strip(" –—:-") or "Bimbingan teknik",
                          steps[2][1].strip(" –—:-") or "Amali seni",
                          "Pengukuhan dan pentaksiran"),
        )
        # Editorial print adaptation of the verified Senja Nan Indah source:
        # same artwork, medium, technique, printed pages, SK and SP.
        if (year,n) == (4,3):
            candidate.update(
                objective="Pada akhir PdP, murid dapat menghasilkan catan suasana senja dengan teknik basah atas basah.",
                evidence="Satu catan suasana senja dengan peralihan warna pada latar dan sekurang-kurangnya dua unsur ruang.",
                stage_titles=("Demonstrasi catan basah atas basah",
                              "Catan suasana senja", "Semakan karya dan PBD"),
                differentiation="Pemulihan: Guna lakaran dua lapis gunung dan cuba dua warna pada cebisan kertas. Pengayaan: Tambah siluet burung untuk menonjolkan suasana dan jelaskan kesannya.",
                safety="Gunakan cat air tidak toksik. Letakkan bekas air di tengah meja dan lap tumpahan segera.",
                pak="Banding hasil dua sapuan pada kertas lembap dan terangkan kesan peralihan warna.",
                stages={
                    "set induksi":"Guru tunjukkan catan senja pada BT ms 8–9. Murid kenal pasti warna langit dan objek di bahagian hadapan.",
                    "aktiviti 1":"Guru tunjuk cara melembapkan kertas dengan span tanpa membiarkan air bertakung. Murid uji dua sapuan cat air bersebelahan pada cebisan kertas lembap dan perhatikan peralihan warnanya.",
                    "aktiviti 2":"Murid lakar garis gunung secara nipis, lembapkan bahagian langit dan sapu dua warna supaya bertemu. Apabila latar tidak lagi terlalu basah, murid tambah gunung, burung atau unsur ruang hadapan tanpa mengaburkan bentuk.",
                    "pbd":"Guru semak peralihan warna dan dua unsur ruang melalui pemerhatian karya. Murid tunjuk bahagian yang menggunakan teknik basah atas basah.",
                    "penutup":"Murid sebut satu cara mengawal air semasa mencatan. Murid susun karya di ruang pengeringan dan kemas alatan.",
                })
        return candidate
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError, csv.Error):
        return None

def fields(r):
    return [{"label": lab, "value": val} for lab,val in [
        ("Standard Kandungan", r["standard_descriptions"]["sk"]),
        ("Standard Pembelajaran", r["standard_descriptions"]["sp"]),
        ("Objektif Pembelajaran",_print(r["objective"])),
        ("Kriteria Kejayaan",_print(r["evidence"])),
        ("Pentaksiran",_print(r["stages"]["pbd"])),
        ("BBM",_print(r["materials"])),
        ("Rujukan Buku Teks",r["book"] if re.search(r"\b(?:ms|muka surat)\b",r["book"],re.I) else "Muka surat "+r["book"]),
        *[(key.title(),_print(r["stages"][key])) for key in _STAGE_NAMES if key != "pbd"],
        ("Pemulihan / Pengayaan", _print(r["differentiation"])),
        ("Keselamatan",_print(r["safety"])),
    ]]

def _sentences(text):
    return re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ŷ])", _print(text))

def render_word(r, target, teacher=None):
    from docx import Document
    from docx.shared import Cm, Pt
    from web.kp2027_bm_premium_candidate_20261204 import _table, _p, _xml, _gap
    from docx.oxml.ns import qn
    teacher = dict(teacher or {})
    if teacher.get("date"):
        dt = date.fromisoformat(teacher["date"])
        teacher["date"], teacher["day"] = dt.strftime("%d/%m/%Y"), _DAY_NAMES[dt.weekday()]
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.25)
    sec.top_margin, sec.bottom_margin = Cm(1.2), Cm(1.15)
    d.styles["Normal"].font.name = "Arial"
    d.styles["Normal"].font.size = Pt(9)
    d.styles["Normal"].paragraph_format.space_after = Pt(0)
    title = d.add_paragraph()
    title.alignment = 1
    title.paragraph_format.space_after = Pt(8)
    run = title.add_run("RANCANGAN PENGAJARAN HARIAN")
    run.bold, run.font.size = True, Pt(14)

    palette = "F2EAF6"
    def shade(cell):
        pr=cell._tc.get_or_add_tcPr()
        fill=pr.find(qn("w:shd"))
        if fill is None:
            _xml(pr,"shd",{"fill":palette})
        else:
            fill.set(qn("w:fill"),palette)
    head = _table(d,1,(11.6,6.9))
    left,right = head.rows[0].cells
    pr=left._tc.get_or_add_tcPr()
    pr.remove(pr.find(qn("w:shd")))
    shade(right)
    for i,(label,value) in enumerate((("Subjek","Pendidikan Seni Visual SK"),
                                      ("Tahun",str(r["year"])),("Unit",r["unit"]),
                                      ("Fokus",r["focus"]),("Teknik",r["technique"]))):
        if not value:
            continue
        p = _p(left,label,bold=True,size=10,before=0,after=1,line=1,first=i==0)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(52))
        p.add_run("\t: "+value).font.size = Pt(10)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for k,label in (("class","Kelas"),("date","Tarikh"),("day","Hari"),("time","Masa"),("students","Bil. Murid")):
        value = teacher.get(k) or ""
        p = _p(right,f"{label}\t: {value}",before=0,after=1)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(58))
    _gap(d)
    data = [
        ("Standard Kandungan",r["standard_descriptions"]["sk"]),
        ("Standard Pembelajaran",r["standard_descriptions"]["sp"]),
        ("Objektif Pembelajaran",_print(r["objective"])),
        ("Kriteria Kejayaan",_print(r["evidence"])),
        ("EMK / Nilai","Kreativiti dan inovasi; tanggungjawab menjaga bahan dan ruang kerja."),
        ("PAK21 / KBAT",r.get("pak", "Menerangkan pilihan atau hasil karya menggunakan bahasa seni.")),
        ("BBM",_print(r["materials"]).rstrip(".")+"." ),
        ("Rujukan Buku Teks",r["book"] if re.search(r"\b(?:ms|muka surat)\b",r["book"],re.I) else "Muka surat "+r["book"]),
        ("Keselamatan",_print(r["safety"])),
    ]
    tbl = _table(d,len(data),(4.65,13.85))
    for row,(label,value) in zip(tbl.rows,data):
        shade(row.cells[0])
        _p(row.cells[0],label,bold=True,first=True,before=1,after=1)
        _p(row.cells[1],value,first=True,before=1,after=1)
    _gap(d)
    t=_table(d,3,(4.65,13.85))
    for row,label in zip(t.rows,("Set Induksi · 5 minit","Aktiviti Utama","Penutup · 5 minit")):
        shade(row.cells[0])
        _p(row.cells[0],label,bold=True,first=True)
    for k,idx in (("set induksi",0),("penutup",2)):
        for i,s in enumerate(_sentences(r["stages"][k]),1):
            _p(t.cell(idx,1),f"{i}.\t{s}",first=i==1,before=0,after=1,indent=True)
    for i,k in enumerate(("aktiviti 1","aktiviti 2","pbd"),1):
        _p(t.cell(1,1),f"Aktiviti {i} – {r['stage_titles'][i-1]} · {_TIMES[i]} minit",
           bold=True,first=i==1,before=3 if i>1 else 0,after=1)
        for j,s in enumerate(_sentences(r["stages"][k]),1):
            _p(t.cell(1,1),f"{j}.\t{s}",before=0,after=1,indent=True)
    _gap(d)
    t=_table(d,2,(4.65,13.85))
    for row,label in zip(t.rows,("Pemulihan / Pengayaan","Refleksi")):
        shade(row.cells[0])
        _p(row.cells[0],label,bold=True,first=True,before=1,after=1)
    _p(t.cell(0,1),_print(r["differentiation"]),first=True,before=1,after=1)
    reflection = teacher.get("reflection") or (
        "___ / ___ murid mencapai kriteria: "+_print(r["evidence"]).rstrip(".")+".\n"
        "___ murid memerlukan bimbingan. Tindakan susulan: ____________________")
    _p(t.cell(1,1),reflection,first=True,before=1,after=1)
    d.save(target)

def document(year, n, fmt, teacher, root=ROOT):
    r=plan(year,n,root)
    if not enabled() or r is None:
        raise ValueError("RPH PSV belum lulus semakan")
    result=BytesIO()
    render_word(r,result,teacher)
    result.seek(0)
    if fmt=="word":
        return result
    if fmt=="pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(result.getvalue(),1,timeout=90))
    raise ValueError("Format PSV tidak sah")
