"""Opt-in staging only: five BM SK Year 3 editorially checked pilot lessons."""
import os,re,json
from io import BytesIO
from pathlib import Path
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH

SOURCE="bm-y3-ordinary-reviewed"
FLAG="CIKGULAJU_BM_Y3_ORDINARY_PILOT_ENABLED"
PREFIX="bm3rph-"
ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/"audits/bm_y3_ordinary_review_pilot_20261207.json").read_text())
APPROVED={r["pdp"]:r for r in d["records"]}
HELD=set(d["held"])
if (d["status"]!="EDITORIAL_REVIEW_PILOT_ONLY" or len(d["records"])!=5 or set(APPROVED)!={1,2,4,5,49}
        or len(HELD)!=28 or not HELD.isdisjoint(APPROVED)
        or any("pkjr" in r["title"].casefold() for r in APPROVED.values())):
    raise ValueError("BM Year 3 staging allowlist changed")
FONT="Carlito"
PINK="F4E6EB"
DARK="492635"
GREY="F7F6F7"
HEADS=("Set Induksi","Aktiviti 1","Aktiviti 2","Aktiviti 3","Penutup")
TIMES=(5,15,20,15,5)

def enabled():
    return os.environ.get(FLAG, "0") == "1"

def normalized(value):
    return " ".join(re.sub(r"^(?:tema|unit)\s+\d+\s*[:.\-–]?\s*", "", str(value).strip(), flags=re.I).casefold().split())

def matches(row, title):
    return any(normalized(row.get(key, "")) == normalized(title) for key in ("value", "label"))

def missing(rows, title):
    return not any(matches(row, title) for row in rows)

def distinct(values):
    return list(dict.fromkeys(values))

def candidates(theme=None, unit=None):
    return [r for r in APPROVED.values()
            if (theme is None or normalized(r["theme"]) == normalized(theme))
            and (unit is None or normalized(r["unit"]) == normalized(unit))]

def add_themes(source, year):
    old = source.list_bm_themes(year)
    if not enabled() or year != 3:
        return old
    return list(old) + [{"value":t,"label":t} for t in distinct(r["theme"] for r in APPROVED.values()) if missing(old,t)]

def _theme(source, theme):
    """A synthetic theme is valid solely when no authoritative equivalent exists."""
    matching = [r for r in source.list_bm_themes(3) if matches(r,theme)]
    if len(matching) > 1:
        raise ValueError("Ambiguous native theme")
    if matching:
        if matching[0]["value"] != theme:
            raise ValueError("Native theme key mismatch")
        return theme
    if theme not in distinct(r["theme"] for r in APPROVED.values()):
        raise ValueError("Unknown review theme")
    return None

def add_units(source, year, theme):
    if not enabled() or year != 3 or not candidates(theme):
        return source.list_bm_units(year,theme)
    native_theme = _theme(source,theme)
    old = source.list_bm_units(year,native_theme) if native_theme is not None else []
    return list(old) + [{"value":u,"label":u} for u in distinct(r["unit"] for r in candidates(theme)) if missing(old,u)]

def _native_topics(source, theme, unit):
    native_theme = _theme(source,theme)
    units = source.list_bm_units(3,native_theme) if native_theme is not None else []
    matching = [r for r in units if matches(r,unit)]
    if len(matching) > 1:
        raise ValueError("Ambiguous native unit")
    if matching:
        if matching[0]["value"] != unit:
            raise ValueError("Native unit key mismatch")
        return source.list_bm_topics(3,native_theme,unit), True
    if unit not in distinct(r["unit"] for r in candidates(theme)):
        raise ValueError("Unknown review unit")
    return [], False

TOPIC_PREFIX = "bm3premium-topic:"

def add_topics(year, theme, unit, rows):
    if not enabled() or year != 3:
        return rows
    extra = []
    for title in distinct(r["title"] for r in candidates(theme,unit)):
        if missing(rows,title):
            extra.append({"value":title,"label":title})
        else:
            # Keep the existing native topic exactly as-is; distinguish reviewed
            # premium selection so no legacy PdP or file is overwritten.
            extra.append({"value":TOPIC_PREFIX+title,"label":title+" — RPH Premium"})
    return list(rows) + extra

def topics(source, year, theme, unit):
    if not enabled() or year != 3 or not candidates(theme,unit):
        return source.list_bm_topics(year,theme,unit)
    old, _ = _native_topics(source,theme,unit)
    return add_topics(year,theme,unit,old)

def new_pdps(source, year, theme, unit, topic):
    if not enabled() or year != 3 or not candidates(theme,unit):
        return None
    old, native = _native_topics(source,theme,unit)
    premium = topic.startswith(TOPIC_PREFIX)
    selected = topic[len(TOPIC_PREFIX):] if premium else topic
    matched = [r for r in candidates(theme,unit) if r["title"] == selected]
    if matched and (missing(old,selected) if not premium else not missing(old,selected)):
        return [{"value":f"{PREFIX}{r['pdp']:03d}", "label":f"PdP {r['pdp']:03d} — {r['title']} • {r['skill']}",
                 "pdp_no":r["pdp"],"skill":r["skill"],"textbook_ref":f"BT1 m/s {r['page']}" if r["page"] is not None else "",
                 "activitybook_ref":r.get("activitybook_ref","")} for r in matched]
    return None if native else []

def resolve(year, unit, token, source=None):
    if not enabled() or year != 3 or not isinstance(token,str) or not re.fullmatch(r"bm3rph-\d{3}",token):
        raise ValueError("Invalid release selection")
    n = int(token[len(PREFIX):])
    if n not in APPROVED or normalized(unit) != normalized(APPROVED[n]["unit"]):
        raise ValueError("Unreleased PdP")
    if source is None:
        from web.authoritative_http_source import AuthoritativeHttpCurriculumSource
        source = AuthoritativeHttpCurriculumSource(os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL","").strip(),
                                                   os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN",""))
    item = APPROVED[n]
    themes = [r["value"] for r in source.list_bm_themes(3) if matches(r,item["theme"])]
    if len(themes)>1:
        raise ValueError("Ambiguous source theme")
    theme = themes[0] if themes else item["theme"]
    old,_ = _native_topics(source,theme,unit)
    # Premium token is an isolated namespace; native choices are not replaced.
    return n

def shade(c,color):
 sh=OxmlElement('w:shd');sh.set(qn('w:fill'),color);c._tc.get_or_add_tcPr().append(sh)
def par(c,s,b=False,sz=9.1,first=False,center=False):
 p=c.paragraphs[0] if first else c.add_paragraph()
 p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1
 if center:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
 rr=p.add_run(s);rr.font.name=FONT;rr.font.size=Pt(sz);rr.bold=b
 return p
def row_width(row,widths):
 for c,w in zip(row.cells,widths):
  c.width=Cm(w);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
 row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
def write(r,out,teacher,body=10):
 d=Document();s=d.sections[0]
 s.page_height=Cm(29.7);s.page_width=Cm(21);s.left_margin=s.right_margin=Cm(1.15);s.top_margin=Cm(.85);s.bottom_margin=Cm(.95);s.footer_distance=Cm(.5)
 d.styles['Normal'].font.name=FONT;d.styles['Normal'].font.size=Pt(body);d.styles['Normal'].paragraph_format.space_after=Pt(0)
 d.core_properties.title=r['title']
 par(d,'RANCANGAN PENGAJARAN HARIAN',True,15,center=True)
 t=d.add_table(1,2);t.style='Table Grid';t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
 wh=(12.2,6.5);row_width(t.rows[0],wh)
 for c,w in zip(t.columns,wh):c.width=Cm(w)
 a,b=t.rows[0].cells;shade(a,PINK);shade(b,GREY)
 par(a,'Bahasa Melayu  |  Tahun 3 SK',False,10,True)
 par(a,r['theme']+'  •  '+r['unit'],False,10)
 par(a,r['title'],True,12)
 par(b,'Maklumat Kelas',True,9.6,True)
 for lab,k in [('Kelas','class'),('Tarikh','date'),('Hari','day'),('Masa','time'),('Bil. Murid','students')]:
  value=str(teacher.get(k) or '___________________')
  if len(value)>64 or any(x in value for x in ('\r','\n','\t')):
   raise ValueError('Invalid teacher field')
  field=par(b,lab+'\t: '+value,False,9.3);field.paragraph_format.tab_stops.add_tab_stop(Cm(1.55))
 gap=par(d,'',False,3)
 t=d.add_table(0,2);t.style='Table Grid';t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
 wh=(3.0,15.7)
 for c,w in zip(t.columns,wh):c.width=Cm(w)
 def row(label,items,sz=body):
  rr=t.add_row();row_width(rr,wh)
  a,b=rr.cells;shade(a,PINK);par(a,label,True,sz,True)
  for i,(s,bold) in enumerate(items):
   p=par(b,s,bold,sz,first=i==0)
   if bold and i>0:p.paragraph_format.space_before=Pt(2)
 def item(label,txt):row(label,[(txt,False)])
 item('Rujukan',r['refs'])
 item('Standard Kandungan',r['sk'])
 item('Standard Pembelajaran',r['sp'])
 obj=r['objective'];ob=obj[:1].upper()+obj[1:];item('Objektif','Pada akhir PdP, murid dapat '+obj+'.')
 item('Kriteria Kejayaan',ob+'.')
 blocks=[]
 for i,steps in enumerate(r['acts']):
  blocks.append((HEADS[i]+' (cadangan '+str(TIMES[i])+' minit)',True))
  blocks.extend((f'{j}. {s}',False) for j,s in enumerate(steps,1))
 row('Langkah PdP',blocks)
 item('Pemulihan',r['rem'])
 item('Pengayaan',r['enr'])
 item('BBM',r['materials'])
 item('EMK / PAK21',f'{r["emk"]}; {r["pak"]}')
 item('Pentaksiran',r['assess']+'. Bukti: '+obj+'.')
 reflection=str(teacher.get("reflection") or "").strip()
 if len(reflection)>350:raise ValueError('Refleksi melebihi had pilot')
 if reflection:row('Refleksi',[(reflection,False)],9)
 else:row('Refleksi',[(f'___ / ___ murid dapat {obj}.',False),('___ murid memerlukan bimbingan. Tindakan susulan: ___________________',False)],9)
 pp=par(s.footer,'PRATONTON SEMAKAN — BUKAN UNTUK EDARAN',True,8,True,True)
 pp.runs[0].font.color.rgb=RGBColor.from_string(DARK)
 d.save(out)


def word(n,teacher):
    if not enabled() or type(n) is not int or n not in APPROVED:
        raise ValueError("BM Year 3 pilot held")
    output=BytesIO()
    write(APPROVED[n],output,teacher)
    return output.getvalue()

def document(n,fmt,teacher):
    raw=word(n,teacher)
    if fmt=="word":return BytesIO(raw)
    if fmt=="pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(raw,1,timeout=90))
    raise ValueError("Invalid document format")
