"""Owner-only read-only catalogue from existing checked-in source functions.

No authenticated legacy routes, private material bytes, Supabase or Drive calls.
All document delivery remains disabled. Never infer approval from a lesson row.
"""
from html import escape
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import re

BANKS={
 "kp27-en-y1-dk":("KP2027 · Tahun 1","Bahasa Inggeris SK — Dokumen Kurikulum"),
 "kp27-en-y1-bright":("KP2027 · Tahun 1","Bahasa Inggeris SK — Bright Minds"),
 "kp27-bm-y1":("KP2027 · Tahun 1","Bahasa Melayu SK"),
 "kp27-math-y1":("KP2027 · Tahun 1","Matematik SK"),
 "kp27-alam-y1":("KP2027 · Tahun 1","Alam dan Manusia SK"),
 "kp27-pi-y1":("KP2027 · Tahun 1","Pendidikan Islam SK"),
 "kp27-moral-y1":("KP2027 · Tahun 1","Pendidikan Moral SK"),
 "kp27-arab-y1":("KP2027 · Tahun 1","Bahasa Arab SK"),
 "kp27-pj-y1":("KP2027 · Tahun 1","Pendidikan Jasmani SK"),
}
for year in range(2,7):
    for code,label in (("BM","Bahasa Melayu"),("ENGLISH","Bahasa Inggeris"),("MORAL","Pendidikan Moral"),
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

# Exact checked-in file SHA256 independently verified against production.
# These are curriculum metadata pins, NOT proof of runtime approved file delivery.
METADATA_PINS={
 "kp2027_math_v11_catalog.json":"440bdb0f96a41aad0b1cbf85ff65486e121c0cadfb008964fdcdf28ccb4f3361",
 "kp2027_alam_v10_catalog.json":"fe2bb169afc34d543ed3a4d46b1c8f482e7ed2e883f74a5ace77ba60e05ce642",
 "kp2027_pj_30_catalog.json":"0b18b645df9a74f4e9c3cb506b1c57eb533d52b6d31dae313e6988cba858e25f",
 "kp2027_pdp_source_labels_v1.json":"790c43995cfd0f322a0e7af54c83d690f33f27b28d767288d978676d108c9c07",
}

@lru_cache(maxsize=4)
def _pinned_metadata(name):
    if name not in METADATA_PINS:raise ValueError("Unknown source metadata")
    path=Path(__file__).resolve().parent/"web"/name
    if path.is_symlink() or not path.is_file() or path.stat().st_size>100000:
        raise ValueError("Source metadata unavailable")
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=METADATA_PINS[name]:raise ValueError("Source metadata changed")
    return json.loads(raw)

def _approved_preview(source):
    import os
    if os.getenv(source.FLAG)!="1":return ()
    return tuple(_row(n,r["content_standard"]["text"],r["title"],
                      "PdP dalam sumber terkunci — muat turun belum disambungkan",
                      r["learning_standard"]["code"])
                 for n,r in sorted(source.inventory().items()) if source.released(n))

# Exact expanded-activity source locks used by the native BM premium source.
# Validate the same metadata parity here without importing its Word renderer.
_BM_EXPANDED_PINS=(
    ("001_003","06bd6245bccd5a9a586865c2f3056509fbcd4bcb"),
    ("004_016","ddcfff2fe2ce5051e9b9284fa995e2261c8d6c62"),
    ("017_033","31fa7add3df5fd974ba88a3d50c6c813701e1173"),
    ("034_067","54dcafba4ab10424942746731e04094edc74009c"),
    ("068_100","b81f6389c60c02a4d6219b36a4e9347edb3c2a20"),
    ("101_129","b319bf284dd4808c82211c352161ccd8c5bd1264"),
    ("130_152","e5ff32f12a6bc620a4dae72e7443c0f997e73917"),
    ("153_178","6d18fde4c28e2cfcee894af121710455fc3e3c80"),
)

def _bm_expanded_ids(candidate,items):
    by_number={row["no"]:row for row in items}
    if len(by_number)!=len(items) or set(by_number)!=set(range(1,179)):
        raise ValueError("Bank tema tidak lengkap")
    result=[]
    for span,pin in _BM_EXPANDED_PINS:
        data=candidate.read_pinned("audits/kp2027_bm_expanded_activity_pdp"+span+"_20261204.json",pin)
        first,last=map(int,span.split("_"))
        theme_pin=next((x[3] for x in candidate.SPECS if x[1]<=first<=last<=x[2]),None)
        records=data["records"]
        if (data["status"]!="DRAFT_NOT_FOR_PUBLICATION" or theme_pin is None or data["source_blob"]!=theme_pin
            or [x["pdp"] for x in records]!=list(range(first,last+1))):
            raise ValueError("Bank tema tidak sepadan")
        for row in records:
            n=row["pdp"]
            source=by_number[n]
            if (n in result or row["sp_code"]!=source["sp"] or row["title"]!=source["tajuk"]
                or len(row["activities"])!=3 or not all(a["title"].strip() and 3<=len(a["steps"])<=5
                         and all(step.strip() for step in a["steps"]) for a in row["activities"])):
                raise ValueError("Aktiviti sumber tidak lengkap")
            result.append(n)
    if result!=list(range(1,179)):raise ValueError("Bank tema tidak lengkap")
    return result

def _bm_kp27():
    from web import kp2027_bm_rpt_aligned as source, kp2027_bm_rph_web as route
    if not source.ready():return ()
    if route.thematic_enabled():
        from web import kp2027_bm_theme_candidate_20261204 as candidate
        items=candidate.candidate_catalogue()
        if [x["no"] for x in items]!=_bm_expanded_ids(candidate,items) or len(items)!=178:
            raise ValueError("Bank tema tidak lengkap")
        return tuple(_row(x["no"],x["unit"],x["tajuk"]+" • "+x["skill"],
                          "Bank tema dalam sumber terkunci — muat turun belum disambungkan",x["sp"])
                     for x in items)
    # Same common A source as production fallback. Preserve its source label,
    # not a fabricated theme replacement or archived B sequence.
    rows=source.approved_source()["A"]
    if set(rows)!={str(i) for i in range(1,179)}:raise ValueError("Bank BM asal tidak lengkap")
    return tuple(_row(n,rows[str(n)]["unit"],rows[str(n)]["title"],
                      "Bank asal RPT terkunci — muat turun belum disambungkan",rows[str(n)]["sp_code"])
                 for n in range(1,179))

def _kp27_math_alam(subject):
    import os
    if subject=="MATH":
        from web import kp2027_math_canary_web as source
        if os.getenv(source.FEATURE_FLAG)!="1":return ()
        catalog=_pinned_metadata("kp2027_math_v11_catalog.json")
        if catalog.get("source_archive_sha256")!=source.SOURCE_SHA:raise ValueError("Source archive mismatch")
        items=catalog["A"]; count=125
    elif subject=="ALAM":
        from web import kp2027_alam_private_web as source
        if os.getenv(source.FEATURE_FLAG)!="1":return ()
        catalog=_pinned_metadata("kp2027_alam_v10_catalog.json")
        if catalog.get("source_archive_sha256")!=source.SOURCE_SHA or catalog.get("lesson_count")!=64:
            raise ValueError("Source archive mismatch")
        items=catalog["items"];count=64
    else:raise ValueError("Unknown subject")
    if set(items)!={str(n) for n in range(1,count+1)}:raise ValueError("Source sequence incomplete")
    labels=_pinned_metadata("kp2027_pdp_source_labels_v1.json")["sp_labels"][subject]
    result=[]
    for n in range(1,count+1):
        row=items[str(n)];sp=row["sp"]
        if any(not isinstance(row.get(fmt),str) or not re.fullmatch(r"[a-f0-9]{64}",row[fmt]) for fmt in ("word","pdf")):
            raise ValueError("Source document manifest mismatch")
        label=labels.get(sp)
        if not isinstance(label,dict) or set(label)!={"unit","tajuk"}:
            raise ValueError("Source unit/tajuk mismatch")
        result.append(_row(n,label["unit"],label["tajuk"],
                           "Metadata RPH sumber — kelulusan fail melalui sandaran belum disahkan",sp))
    return tuple(result)

def _kp27_pj30():
    import os
    from web import kp2027_pj_private_web as source
    if os.getenv(source.FEATURE_FLAG)!="1":return ()
    catalog=_pinned_metadata("kp2027_pj_30_catalog.json")
    if catalog.get("edition")!="pj-sk-t1-2027-30m-v1":raise ValueError("Source PJ edition mismatch")
    items=catalog["items"]
    if [r["no"] for r in items]!=list(range(1,97)) or len({r["id"] for r in items})!=96:
        raise ValueError("Source PJ sequence mismatch")
    return tuple(_row(r["no"],r["unit"],r["tajuk"],
                      "Katalog sumber 30 minit — kelulusan fail melalui sandaran belum disahkan",r["sp"])
                 for r in items)

def _bm_kssr(year):
    from importlib import import_module
    names={2:"bm_y2_ordinary_release_20261206",3:"bm_y3_ordinary_review_pilot_20261207",
           4:"bm_y4_ordinary_release_20261207",5:"bm_y5_ordinary_release_20261207",6:"bm_y6_ordinary_release_20261207"}
    source=import_module("web."+names[year])
    if not source.enabled():return ()
    result=[]
    for n,r in sorted(source.APPROVED.items()):
        if r.get("pdp")!=n or "pkjr" in r["title"].casefold():raise ValueError("Unexpected BM reviewed record")
        # Preserve actual Tema/Unit and title, with skill label in PdP row.
        # The local manifests have either SP code or code + full wording.
        sp=r["sp"].split(" — ",1)[0]
        result.append(_row(n,r["theme"]+" • "+r["unit"],r["title"]+" • "+r["skill"],
                           "Allowlist editorial diluluskan — muat turun melalui sandaran belum disambungkan",sp))
    return tuple(result)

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
    if bank=="kp27-pi-y1":
        from web import kp2027_pi_y1_rph_web as source
        return _approved_preview(source)
    if bank=="kp27-moral-y1":
        from web import kp2027_moral_y1_rph_web as source
        return _approved_preview(source)
    if bank=="kp27-arab-y1":
        from web import kp2027_arabic_y1_rph_web as source
        return _approved_preview(source)
    if bank=="kp27-bm-y1":return _bm_kp27()
    if bank=="kp27-math-y1":return _kp27_math_alam("MATH")
    if bank=="kp27-alam-y1":return _kp27_math_alam("ALAM")
    if bank=="kp27-pj-y1":return _kp27_pj30()
    # Actual existing public-facing source catalogue for KSSR, not verified
    # RPH files. It is intentionally described as the source preview.
    _,subject,yr=bank.split("-")
    year=int(yr[1:])
    subject=subject.upper()
    if subject=="BM":return _bm_kssr(year)
    from web.unified_rph_web import source_records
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
SUBJECTS={"BM":"Bahasa Melayu","ENGLISH":"Bahasa Inggeris","MORAL":"Pendidikan Moral","PJ":"Pendidikan Jasmani",
          "PK":"Pendidikan Kesihatan","PSV":"Pendidikan Seni Visual"}
KP2027_SUBJECTS={"BM":"Bahasa Melayu","ENGLISH":"Bahasa Inggeris","MATH":"Matematik",
                 "ALAM":"Alam dan Manusia","PI":"Pendidikan Islam","MORAL":"Pendidikan Moral",
                 "ARAB":"Bahasa Arab","PJ":"Pendidikan Jasmani"}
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
        if bank.startswith("kp27-en-"):
            result={"curriculum":"kp2027","stream":"sk","subject":"ENGLISH","year":"1",
                    "version":"bright" if bank.endswith("-bright") else "dk"}
        elif bank.startswith("kp27-"):
            result={"curriculum":"kp2027","stream":"sk","subject":bank.split("-")[1].upper(),"year":"1"}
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

def render_catalogue(query=None, loader=load_bank, individual_csrf=None):
    """Only call inside verified owner context; no network/legacy auth."""
    q=_canonical_query({} if query is None else query)
    curriculum=q.get("curriculum","");stream=q.get("stream","");subject=q.get("subject","")
    year=q.get("year","");version=q.get("version","");unit=q.get("unit","");lesson=q.get("lesson","")
    html=['<section class="app-view" id="view-backup-rph"><h2>Sediakan RPH</h2>',
          '<p>Semak katalog PdP sedia ada melalui sumber tempatan sedia ada. Tiada sambungan Supabase digunakan. '
          +('Hanya Word asal PdP 001 Bright Minds boleh diuji oleh pemilik yang telah disahkan; fail lain belum disambungkan.</p>' if individual_csrf else 'Fail Word/PDF belum boleh dimuat turun melalui sandaran.</p>')]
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
    choices=KP2027_SUBJECTS if curriculum=="kp2027" else {k:v+(" (sumber disemak)" if k=="BM" else " (pratonton sumber)") for k,v in SUBJECTS.items()}
    stage=next_choice("subject","Subjek",choices,subject,prev,(year,version,unit,lesson))
    if stage is not True:
        return done("Pilihan subjek tidak sah atau belum disambungkan." if stage is False else "Subjek lain belum disambungkan ke katalog sandaran.")
    prev["subject"]=subject
    years={"1":"Tahun 1"} if curriculum=="kp2027" else {str(n):f"Tahun {n}" for n in range(2,7)}
    stage=next_choice("year","Tahun",years,year,prev,(version,unit,lesson))
    if stage is not True:
        return done("Pilihan tahun tidak sah atau belum disambungkan." if stage is False else "Tahun lain belum disambungkan ke katalog sandaran.")
    prev["year"]=year
    if curriculum=="kp2027" and subject=="ENGLISH":
        stage=next_choice("version","Versi",VERSIONS,version,prev,(unit,lesson))
        if stage is not True:return done("Pilihan versi tidak sah." if stage is False else None)
        prev["version"]=version
        bank="kp27-en-y1-"+version
    else:
        if version:return done("Versi ini tidak tersedia bagi subjek yang dipilih.")
        bank=f"kp27-{subject.lower()}-y1" if curriculum=="kp2027" else f"kssr-{subject.lower()}-y{year}"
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
    word='<button type="button" disabled>Muat turun Word</button>'
    status=selected["status"]
    if (bank=="kp27-en-y1-bright" and selected["no"]==1
            and isinstance(individual_csrf,str) and re.fullmatch(r"[A-Za-z0-9_-]{43}",individual_csrf)):
        status="Word asal tersedia untuk ujian akses pemilik; pengesahan dibuat apabila diminta."
        word=('<form method="post" action="/api/auth/backup-owner/individual-rph">'
              +_hidden("csrf",individual_csrf)+'<button type="submit">Muat turun Word</button></form>')
    html.append('<p><strong>Status:</strong> '+escape(status)+'</p>'+word+' <button type="button" disabled>Muat turun PDF</button></section>')
    return done()
