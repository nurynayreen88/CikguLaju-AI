"""BM SK print layout uses the same primitives as approved BM Year 2."""
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Cm, Pt
from web.kp2027_bm_premium_candidate_20261204 import _table, _xml, _p, _gap, _body_row, COLOR

SKILL={"1":"Mendengar dan Bertutur","2":"Membaca","3":"Menulis","4":"Seni Bahasa","5":"Tatabahasa"}
ACT_DEFAULT=("Bimbingan kemahiran","Latihan berfokus","Pentaksiran dan pengukuhan")

def render_word(r,target,teacher=None,pilot=False,release=False):
    teacher=teacher or {}
    d=Document();sec=d.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin=Cm(.85 if release else 1.2);sec.bottom_margin=Cm(.85 if release else 1.15);sec.footer_distance=Cm(.45)
    normal=d.styles["Normal"];normal.font.name="Arial";normal.font.size=Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    title=d.add_paragraph();title.alignment=1;title.paragraph_format.space_after=Pt(8)
    run=title.add_run("RANCANGAN PENGAJARAN HARIAN");run.bold=True;run.font.size=Pt(14)
    head=_table(d,1,(11.6,6.9));left,right=head.rows[0].cells
    _xml(right._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    if release:
        left.vertical_alignment=right.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
        _p(left,"Maklumat Subjek",bold=True,before=0,after=1,first=True)
    for i,(label,value) in enumerate((("Subjek","Bahasa Melayu SK"),("Tahun",str(r.get("year",3))),("Tema",r["theme"]),
        ("Unit",r["unit"]),("Tajuk",r["title"]),("Kemahiran",SKILL[r["sp"][0]]))):
        p=_p(left,label,bold=True,size=9 if release else 11,before=0,after=1,line=1,
             first=i==0 and not release)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(75.1))
        if release:
            p.paragraph_format.left_indent=Pt(82)
            p.paragraph_format.first_line_indent=Pt(-82)
        run=p.add_run("\t: "+value);run.bold=False;run.font.size=Pt(9 if release else 11)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for label,key in (("Kelas","class"),("Tarikh","date"),("Hari","day"),("Masa","time"),("Bil. Murid","students")):
        v=str(teacher.get(key) or "")
        if len(v)>64 or any(x in v for x in ("\r","\n","\t")):raise ValueError("Invalid teacher field")
        p=_p(right,label+"\t:" + (" "+v if v else ""),before=0,after=1)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(58))
        if release:
            p.paragraph_format.left_indent=Pt(65)
            p.paragraph_format.first_line_indent=Pt(-65)
    _gap(d)
    obj=r["objective"]; criteria=obj[:1].upper()+obj[1:]+"."
    bbm=r["materials"].rstrip(".")+". Rujukan: "+r["refs"].rstrip(".")+"."
    rows=[("Standard Kandungan",r["sk"]),("Standard Pembelajaran",r["sp"]),
          ("Objektif Pembelajaran","Pada akhir PdP, murid dapat "+obj+"."),("Kriteria Kejayaan",criteria),
          ("EMK / Nilai",r["emk"]),("PAK21 / KBAT",r["pak"]),("BBM",bbm),
          ("Pentaksiran / PBD",r["assess"]+". Bukti: "+criteria)]
    t=_table(d,len(rows),(4.65,13.85))
    for row,(label,value) in zip(t.rows,rows):
        _body_row(row,label,value)
    _gap(d)
    act=_table(d,3,(4.65,13.85))
    for row,label in zip(act.rows,("Set Induksi","Aktiviti Utama","Penutup")):_p(row.cells[0],label,bold=True,first=True)
    for c,steps in ((act.cell(0,1),r["acts"][0]),(act.cell(2,1),r["acts"][4])):
        for j,step in enumerate(steps,1):_p(c,f"{j}.\t{step}",before=0,after=1,indent=True,first=j==1)
    for i,(label,steps) in enumerate(zip(r.get("act_titles",ACT_DEFAULT),r["acts"][1:4]),1):
        _p(act.cell(1,1),f"Aktiviti {i} – {label}",bold=True,before=4 if i>1 else 0,after=1,first=i==1)
        for j,step in enumerate(steps,1):_p(act.cell(1,1),f"{j}.\t{step}",before=0,after=1,indent=True)
    _gap(d)
    foot=_table(d,2,(4.65,13.85))
    for i,label in enumerate(("Pemulihan / Pengayaan","Refleksi")):_p(foot.cell(i,0),label,bold=True,first=True)
    for i,(label,key) in enumerate((("Pemulihan: ","rem"),("Pengayaan: ","enr"))):
        p=_p(foot.cell(0,1),label,bold=True,before=0,after=1,first=i==0)
        p.add_run(r[key])
    reflection=str(teacher.get("reflection") or "").strip()
    if len(reflection)>350:raise ValueError("Refleksi melebihi had semakan")
    if release and not reflection:
        reflection=(criteria+"\nBilangan murid menguasai:"
                    "\nBilangan murid belum menguasai:\nSusulan: "+r["rem"])
    if not reflection:reflection=f"___ / ___ murid dapat {obj}.\n___ murid memerlukan bimbingan. Tindakan susulan: ___________________"
    _p(foot.cell(1,1),reflection,first=True)
    f=sec.footer.paragraphs[0];f.alignment=1
    msg="PRATONTON SEMAKAN — BUKAN UNTUK EDARAN" if pilot else ("CALON SEMAKAN SUMBER DAN CETAK" if r["reviewed_source"] else "DRAF SEMAKAN CETAKAN — PADANAN SUMBER BELUM DIMUKTAMADKAN")
    if release and (pilot or not r.get("reviewed_source")):raise ValueError("Unreviewed BM3 document")
    if not release:
        stamp=f.add_run(msg);stamp.font.size=Pt(8)
    from web.rph_black_type import apply as apply_house_type
    apply_house_type(d)
    d.save(target)
