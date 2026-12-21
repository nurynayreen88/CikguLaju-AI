"""Owner-only read-only catalogue from existing checked-in source functions.

No authenticated legacy routes, private material bytes, Supabase or Drive calls.
All document delivery remains disabled. Never infer approval from a lesson row.
"""
from html import escape
from functools import lru_cache

BANKS={
 "kp27-en-y1-dk":("KP2027 · Tahun 1","Bahasa Inggeris SK — Dokumen Kurikulum"),
 "kp27-en-y1-bright":("KP2027 · Tahun 1","Bahasa Inggeris SK — Bright Minds"),
}
for year in range(2,7):
    for code,label in (("ENGLISH","Bahasa Inggeris"),("MORAL","Pendidikan Moral"),
                       ("PJ","Pendidikan Jasmani"),("PK","Pendidikan Kesihatan"),("PSV","Pendidikan Seni Visual")):
        BANKS[f"kssr-{code.lower()}-y{year}"]=(f"KSSR · Tahun {year}",label+" (pratonton sumber)")

def _safe_text(value,maxlen=300):
    return isinstance(value,str) and 0<len(value)<=maxlen and bool(value.strip())

def _row(number,unit,title,status,sp="",reference=""):
    if (type(number) is not int or not 1<=number<=1000 or not _safe_text(unit) or
        not _safe_text(title,500) or not _safe_text(status,300) or
        (sp and not _safe_text(sp,160)) or (reference and not _safe_text(reference,300))):
        raise ValueError("Invalid source catalogue record")
    return {"no":number,"unit":unit,"title":title,"status":status,"sp":sp,"reference":reference}

@lru_cache(maxsize=18)
def load_bank(bank):
    import os
    if bank not in BANKS:raise ValueError("Unknown bank")
    if bank=="kp27-en-y1-bright":
        from web import kp2027_english_y1_v2_private as source
        if os.getenv(source.FLAG)!="1":return ()
        # Deliberately invoke only checked-in locked metadata; catalogue(config)
        # calls Supabase. Do not claim availability of archive/file delivery.
        return tuple(_row(x["no"],x["unit"],x["tajuk"],
                          "Katalog terkunci — fail sandaran belum disahkan",x["sp"])
                     for x in source._read_catalogue())
    if bank=="kp27-en-y1-dk":
        from web import kp2027_english_y1_rph_web as source
        if os.getenv(source.FLAG)!="1":return ()
        return tuple(_row(n,r["content_standard"]["text"],r["title"],
                          "PdP dalam sumber terkunci — muat turun belum disambungkan",
                          r["learning_standard"]["code"])
                     for n,r in sorted(source.inventory().items()) if source.released(n))
    # Actual existing public-facing source catalogue for KSSR, not verified
    # RPH files. It is intentionally described as the source preview.
    from web.unified_rph_web import source_records
    _,subject,yr=bank.split("-")
    year=int(yr[1:])
    subject=subject.upper()
    component=subject if subject in ("PJ","PK") else None
    if component:subject="PJPK"
    rows=source_records(year,subject,component)
    return tuple(_row(r["lesson"],r["unit"],r["label"],
                      str(r["status"])+" · Paparan sumber sahaja",reference=r.get("textbook_ref") or "")
                 for r in rows)

def _option(value,label,selected):
    return '<option value="'+escape(str(value),quote=True)+'"'+(' selected' if str(value)==str(selected) else '')+'>'+escape(label)+'</option>'
def _form(content):
    return '<form method="get" action="/menu/sediakan-rph">'+content+'</form>'
def _select(name,label,options):
    return '<label for="rph-backup-'+name+'">'+label+'</label><select name="'+name+'" id="rph-backup-'+name+'">'+options+'</select>'
def _hidden(name,value):
    return '<input type="hidden" name="'+name+'" value="'+escape(str(value),quote=True)+'">'

def render_catalogue(query=None, loader=load_bank):
    """Only call inside verified owner context; no network/legacy auth."""
    query={} if query is None else query
    if not isinstance(query,dict) or set(query)-{"bank","unit","lesson"} or any(type(v) is not str or len(v)>300 for v in query.values()):
        raise ValueError("Invalid selection")
    bank=query.get("bank","");unit=query.get("unit","");lesson=query.get("lesson","")
    html=['<section class="app-view" id="view-backup-rph"><h2>Sediakan RPH</h2>',
          '<p>Semak katalog PdP sedia ada melalui sumber tempatan yang dikunci. Tiada sambungan Supabase digunakan. '
          'Fail Word/PDF belum boleh dimuat turun melalui sandaran.</p>']
    options=['<option value="">Pilih kurikulum, tahun dan subjek</option>']
    previous=None
    for key,(group,label) in BANKS.items():
        if group!=previous:
            if previous is not None:options.append("</optgroup>")
            options.append('<optgroup label="'+escape(group,quote=True)+'">')
            previous=group
        options.append(_option(key,label,bank))
    options.append("</optgroup>")
    html.append(_form(_select("bank","Kurikulum · Tahun · Subjek","".join(options))+'<button type="submit">Pilih sumber</button>'))
    if bank not in BANKS:
        if bank or unit or lesson:html.append('<p class="notice">Pilihan sumber tidak sah.</p>')
        return "".join(html)+"</section>"
    try:
        rows=loader(bank)
    except Exception:
        html.append('<p class="notice">Katalog sumber belum tersedia. Sila cuba kemudian.</p>')
        return "".join(html)+"</section>"
    if not rows:
        html.append('<p class="notice">Sumber katalog ini belum tersedia melalui sandaran.</p>')
        return "".join(html)+"</section>"
    # Strict exact source row values and unique lesson IDs within bank.
    if len(rows)>1000 or len({r["no"] for r in rows})!=len(rows):
        raise ValueError("Ambiguous source catalogue")
    units=list(dict.fromkeys(r["unit"] for r in rows))
    label="Unit/Tajuk" if bank not in tuple(k for k in BANKS if "-pk-" in k) else "Bidang"
    html.append('<p class="notice">'+str(len(rows))+' PdP dalam katalog sumber ini. Bukan bilangan fail yang tersedia untuk muat turun.</p>')
    html.append(_form(_hidden("bank",bank)+_select("unit",label,'<option value="">Pilih unit/tajuk</option>'+"".join(_option(x,x,unit) for x in units))+'<button type="submit">Pilih unit/tajuk</button>'))
    if unit not in units:
        if unit or lesson:html.append('<p class="notice">Unit/tajuk tidak sah. Pilih semula daripada katalog.</p>')
        return "".join(html)+"</section>"
    matches=[r for r in rows if r["unit"]==unit]
    html.append(_form(_hidden("bank",bank)+_hidden("unit",unit)+_select("lesson","Lesson/PdP",'<option value="">Pilih PdP</option>'+"".join(_option(r["no"],f'{r["no"]:03d} — {r["title"]}',lesson) for r in matches))+'<button type="submit">Lihat butiran PdP</button>'))
    selected=next((r for r in matches if str(r["no"])==lesson),None)
    if selected:
        html.append('<section class="rph-guide"><h3>'+escape(f'PdP {selected["no"]:03d} — {selected["title"]}')+'</h3><p><strong>Unit/Tajuk:</strong> '+escape(selected["unit"])+'</p>')
        if selected["sp"]:html.append('<p><strong>Standard Pembelajaran:</strong> '+escape(selected["sp"])+'</p>')
        if selected["reference"]:html.append('<p><strong>Rujukan:</strong> '+escape(selected["reference"])+'</p>')
        html.append('<p><strong>Status:</strong> '+escape(selected["status"])+'</p><button type="button" disabled>Muat turun Word</button> <button type="button" disabled>Muat turun PDF</button></section>')
    elif lesson:
        html.append('<p class="notice">PdP tidak sepadan dengan unit ini.</p>')
    return "".join(html)+"</section>"
