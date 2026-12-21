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

# The available source families remain unchanged. The categories below map
# to exact existing bank keys; nothing else becomes a downloadable source.
CATEGORY_KEYS=frozenset(("curriculum","stream","subject","year","version","unit","lesson"))
SUBJECTS={"ENGLISH":"Bahasa Inggeris","MORAL":"Pendidikan Moral","PJ":"Pendidikan Jasmani",
          "PK":"Pendidikan Kesihatan","PSV":"Pendidikan Seni Visual"}
STREAMS={"sk":"SK (Sekolah Kebangsaan)","sjkc":"SJKC — belum disambungkan",
         "sjkt":"SJKT — belum disambungkan","ppki":"PPKI — belum disambungkan"}
VERSIONS={"dk":"Dokumen Kurikulum","bright":"Bright Minds (Berdasarkan Buku Teks)"}

def _canonical_query(query):
    if not isinstance(query,dict) or any(type(v) is not str or len(v)>300 for v in query.values()):
        raise ValueError("Invalid selection")
    if "bank" in query:
        # Preserve already-issued links, but do not accept mixed bank and
        # category parameters or generate any combined-bank selector.
        if set(query)-{"bank","unit","lesson"}:raise ValueError("Mixed catalogue selection")
        bank=query["bank"]
        if bank not in BANKS:raise ValueError("Unknown bank")
        if bank.startswith("kp27-"):
            result={"curriculum":"kp2027","stream":"sk","subject":"ENGLISH","year":"1",
                    "version":"bright" if bank.endswith("-bright") else "dk"}
        else:
            _,subject,year=bank.split("-")
            result={"curriculum":"kssr","stream":"sk","subject":subject.upper(),"year":year[1:]}
        result.update({k:query[k] for k in ("unit","lesson") if k in query})
        return result
    if set(query)-CATEGORY_KEYS:raise ValueError("Invalid selection")
    return query

def _choice(name,label,choices,current,previous):
    options='<option value="">Pilih '+escape(label.lower())+'</option>'+''.join(_option(k,v,current) for k,v in choices.items())
    return _form("".join(_hidden(k,v) for k,v in previous.items())+_select(name,label,options)+'<button type="submit">Pilih '+escape(label.lower())+'</button>')

def render_catalogue(query=None, loader=load_bank):
    """Only call inside verified owner context; no network/legacy auth."""
    q=_canonical_query({} if query is None else query)
    curriculum=q.get("curriculum","");stream=q.get("stream","");subject=q.get("subject","")
    year=q.get("year","");version=q.get("version","");unit=q.get("unit","");lesson=q.get("lesson","")
    html=['<section class="app-view" id="view-backup-rph"><h2>Sediakan RPH</h2>',
          '<p>Semak katalog PdP sedia ada melalui sumber tempatan sedia ada. Tiada sambungan Supabase digunakan. '
          'Fail Word/PDF belum boleh dimuat turun melalui sandaran.</p>']
    def done(message=None):
        if message:html.append('<p class="notice">'+escape(message)+'</p>')
        return "".join(html)+"</section>"
    def next_choice(name,label,choices,value,prev,downstream):
        html.append(_choice(name,label,choices,value,prev))
        if value not in choices:
            if value or any(downstream):return False
            return None
        return True
    prev={}
    stage=next_choice("curriculum","Kurikulum",{"kp2027":"KP2027","kssr":"KSSR Semakan 2017"},curriculum,prev,
                      (stream,subject,year,version,unit,lesson))
    if stage is not True:return done("Pilihan kurikulum tidak sah." if stage is False else None)
    prev["curriculum"]=curriculum
    stage=next_choice("stream","Aliran",STREAMS,stream,prev,(subject,year,version,unit,lesson))
    if stage is not True:return done("Pilihan aliran tidak sah." if stage is False else None)
    prev["stream"]=stream
    if stream!="sk":
        return done("Aliran ini belum disambungkan ke katalog sandaran. Tiada pilihan atau fail disahkan untuk aliran ini.")
    choices={"ENGLISH":SUBJECTS["ENGLISH"]} if curriculum=="kp2027" else {k:v+" (pratonton sumber)" for k,v in SUBJECTS.items()}
    stage=next_choice("subject","Subjek",choices,subject,prev,(year,version,unit,lesson))
    if stage is not True:
        return done("Pilihan subjek tidak sah atau belum disambungkan." if stage is False else "Subjek lain belum disambungkan ke katalog sandaran.")
    prev["subject"]=subject
    years={"1":"Tahun 1"} if curriculum=="kp2027" else {str(n):f"Tahun {n}" for n in range(2,7)}
    stage=next_choice("year","Tahun",years,year,prev,(version,unit,lesson))
    if stage is not True:
        return done("Pilihan tahun tidak sah atau belum disambungkan." if stage is False else "Tahun lain belum disambungkan ke katalog sandaran.")
    prev["year"]=year
    if curriculum=="kp2027":
        stage=next_choice("version","Versi",VERSIONS,version,prev,(unit,lesson))
        if stage is not True:return done("Pilihan versi tidak sah." if stage is False else None)
        prev["version"]=version
        bank="kp27-en-y1-"+version
    else:
        if version:return done("Versi ini tidak tersedia bagi sumber KSSR.")
        bank=f"kssr-{subject.lower()}-y{year}"
    if bank not in BANKS:return done("Pilihan sumber belum disambungkan.")
    try:rows=loader(bank)
    except Exception:return done("Katalog sumber belum tersedia. Sila cuba kemudian.")
    if not rows:return done("Sumber katalog ini belum tersedia melalui sandaran.")
    if len(rows)>1000 or len({r["no"] for r in rows})!=len(rows):raise ValueError("Ambiguous source catalogue")
    units=list(dict.fromkeys(r["unit"] for r in rows))
    label="Bidang" if subject=="PK" else "Unit/Tema/Tajuk"
    html.append('<p class="notice">'+str(len(rows))+' PdP dalam katalog sumber ini. Bukan bilangan fail yang tersedia untuk muat turun.</p>')
    stage=next_choice("unit",label,{x:x for x in units},unit,prev,(lesson,))
    if stage is not True:return done("Unit/tajuk tidak sah. Pilih semula daripada katalog." if stage is False else None)
    prev["unit"]=unit
    matches=[r for r in rows if r["unit"]==unit]
    options={str(r["no"]):f'{r["no"]:03d} — {r["title"]}' for r in matches}
    stage=next_choice("lesson","PdP",options,lesson,prev,())
    if stage is not True:return done("PdP tidak sepadan dengan unit ini." if stage is False else None)
    selected=next(r for r in matches if str(r["no"])==lesson)
    html.append('<section class="rph-guide"><h3>'+escape(f'PdP {selected["no"]:03d} — {selected["title"]}')+'</h3><p><strong>Unit/Tajuk:</strong> '+escape(selected["unit"])+'</p>')
    if selected["sp"]:html.append('<p><strong>Standard Pembelajaran:</strong> '+escape(selected["sp"])+'</p>')
    if selected["reference"]:html.append('<p><strong>Rujukan:</strong> '+escape(selected["reference"])+'</p>')
    html.append('<p><strong>Status:</strong> '+escape(selected["status"])+'</p><button type="button" disabled>Muat turun Word</button> <button type="button" disabled>Muat turun PDF</button></section>')
    return done()
