"""Auth-gated Transisi Tahun 1 private downloads. Shared menus remain unchanged."""
from functools import lru_cache, wraps
from io import BytesIO
import hashlib
from pathlib import Path
import json
import os
import re
from secrets import token_urlsafe
from time import perf_counter
from jinja2.utils import htmlsafe_json_dumps
from zipfile import ZipFile, BadZipFile

from flask import Blueprint, Response, abort, make_response, redirect, render_template_string, request, send_file, url_for

FLAG = "CIKGULAJU_TRANSISI_REVIEW_ENABLED"
LIVE_FLAG = "CIKGULAJU_TRANSISI_VARIASI_ENABLED"
RELEASE = "variasi-20261207"
RELEASE_MANIFEST = Path(__file__).resolve().parents[1] / "config" / "transisi_t1_variasi_release.json"
PANEL_ASSET = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "transisi-panel.js"
PANEL_PATH = "/menu/transisi-tahun-1"
PANEL_LINK = '<a class="sidebar-tab" id="transisi-tahun-1-entry" data-web-view="transisi" href="/menu/transisi-tahun-1" data-page-title="Transisi Tahun 1" aria-controls="view-transisi"><span aria-hidden="true">🌱</span> Transisi Tahun 1</a>\n    ' 
ROOT_ENV = "CIKGULAJU_TRANSISI_REVIEW_DIR"
BASE = "/transisi-tahun-1"
PHASES = ("Fasa Penyesuaian", "Fasa Kesediaan")
FILE = re.compile(r"pdp/[a-z0-9-]{1,80}/[a-z0-9-]{1,120}\.zip\Z")
FULL = "Pakej_Modul_Transisi_dengan_RPH_dan_Templat_Guru.zip"
BANK = "Bank_Templat_Guru_Transisi_Klik_dan_Cetak.pdf"
NAV_ANCHOR = '<button type="button" class="sidebar-tab" data-web-view="rpt"'
NAV_LINK_ANCHOR = '<a class="sidebar-tab" data-web-view="rpt"'
NAV_LINK = '<a class="sidebar-tab" id="transisi-tahun-1-entry" href="/transisi-tahun-1" style="text-decoration:none"><span aria-hidden="true">🌱</span> Transisi Tahun 1</a>\n    '

PDF = "application/pdf"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PARTS = {
    "rph-word": ("RPH Word", "RPH.docx", WORD, "rph.docx"),
    "rph-pdf": ("RPH PDF", "RPH.pdf", PDF, "rph.pdf"),
    "lembaran": ("Lembaran Murid", "Lembaran_Murid.pdf", PDF, "lembaran.pdf"),
    "bbm": ("Templat BBM", "Templat_Cetak_BBM.pdf", PDF, "bbm.pdf"),
    "kad-nama": ("Kad Nama Murid (boleh isi)", "B01_Kad_Nama_Murid_Isi_Sekali.pdf", PDF, "kad-nama.pdf"),
    "kad-tersuai": ("Kad Tersuai dan Pelan (boleh isi)", "B02_Kad_Tersuai_dan_Pelan_Kelas.pdf", PDF, "kad-tersuai.pdf"),
}
MAX_PART = 32_000_000

def _parts(row):
    names = ["rph-word","rph-pdf"]
    if row["worksheets"]:
        names.append("lembaran")
    if any(c not in ("B01","B02") for c in row["templates"]):
        names.append("bbm")
    if "B01" in row["templates"]: names.append("kad-nama")
    if "B02" in row["templates"]: names.append("kad-tersuai")
    return [(n, PARTS[n][0]) for n in names]

def _member(raw, filename):
    with ZipFile(BytesIO(raw)) as z:
        matches = [x for x in z.infolist() if x.filename == filename]
        if len(matches) != 1 or not 0 < matches[0].file_size <= MAX_PART:
            raise ValueError("Invalid material in verified bundle")
        with z.open(matches[0]) as member:
            data = member.read(MAX_PART+1)
            if len(data) != matches[0].file_size:
                raise ValueError("Invalid material size")
            return data

def _admin_status():
    from web.teacher_profile_routes import _auth
    from web.admin_usage_web import allowed_admin_ids
    _, uid, err = _auth()
    if err is not None:
        return err[1]
    return 200 if type(uid) is int and uid in allowed_admin_ids() else 403

def _paid_status():
    from web.english_rpt_2027_http import _account, _has_paid_access
    account, err = _account()
    if err is not None:
        return err[1]
    return 200 if _has_paid_access(account) else 403

def _root():
    raw = os.environ.get(ROOT_ENV, "")
    if not raw or not Path(raw).is_absolute():
        raise ValueError("Private transition storage not configured")
    return Path(raw).resolve(strict=True)

@lru_cache(maxsize=4)
def _load(root, mtime, size):
    return _validate_rows(json.loads((root / "katalog.json").read_text(encoding="utf-8")))

def _validate_rows(data):
    if not isinstance(data, list) or len(data) != 110:
        raise ValueError("Incomplete transition catalogue")
    result = {}
    for pdp_no, x in enumerate(data, start=1):
        f, phase, theme, title = (x[k] for k in ("file", "phase", "theme", "title"))
        refs, codes = x["worksheets"], x["templates"]
        if (not isinstance(f,str) or not FILE.fullmatch(f) or f in result
            or phase not in PHASES
            or any(not isinstance(v,str) or not 1 <= len(v) <= 160 for v in (theme,title))
            or x["minutes"] not in (30,60)
            or not isinstance(refs,list) or any(type(n) is not int or not 3<=n<=122 for n in refs)
            or not isinstance(codes,list) or not codes
            or any(not isinstance(c,str) or not re.fullmatch(r"B(?:0[1-9]|[1-3]\d)",c) for c in codes)
            or type(x["bytes"]) is not int or not 1000 <= x["bytes"] <= 32_000_000):
            raise ValueError("Invalid transition catalogue entry")
        result[f] = {k:x[k] for k in ("file","phase","theme","title","minutes","worksheets","templates","bytes")}
        result[f]["pdp_no"] = pdp_no
    if len({(x["phase"],x["theme"]) for x in result.values()}) != 20:
        raise ValueError("Incomplete thematic index")
    return result

def _catalog(root):
    st = (root / "katalog.json").stat()
    if not 0 < st.st_size <= 230_000:
        raise ValueError("Invalid manifest size")
    return _load(root, st.st_mtime_ns, st.st_size)

def _asset(root, relative, expected=None):
    f = (root / relative).resolve(strict=True)
    if not f.is_relative_to(root) or not f.is_file():
        raise FileNotFoundError(relative)
    size = f.stat().st_size
    if size <= 0 or size > 35_000_000 or (expected is not None and size != expected):
        raise FileNotFoundError(relative)
    return f

@lru_cache(maxsize=1)
def _release_manifest():
    manifest = json.loads(RELEASE_MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("release") != RELEASE or set(manifest["files"]) != {FULL,BANK}:
        raise ValueError("Unexpected release manifest")
    rows = _validate_rows(manifest["lessons"])
    records = {x["file"]: x for x in manifest["lessons"]} | manifest["files"]
    for key,item in records.items():
        if (not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
            or type(item["bytes"]) is not int or not 1000<=item["bytes"]<=35_000_000):
            raise ValueError("Invalid asset digest")
    return rows, records

@lru_cache(maxsize=2)
def _storage(secret):
    from tools.import_materials_universal import PrivateStorage
    return PrivateStorage(secret)

def _verified_blob(file):
    from tools.import_materials_universal import BUCKET
    _, records = _release_manifest()
    item = records[file]
    secret = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
    object_path = f"transisi-2027/{RELEASE}/{item['sha256']}/{Path(file).name}"
    url = "/storage/v1/object/authenticated/" + BUCKET + "/" + object_path
    body = _storage(secret).request(url, limit=item["bytes"])
    if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
        raise ValueError("Transition asset verification failed")
    return body

PAGE = """<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Transisi Tahun 1 · CikguLaju</title>
<style nonce="{{nonce}}">
:root{font:16px system-ui,sans-serif;color:#173d37;background:#f5f8f7}*{box-sizing:border-box}
body{max-width:1000px;margin:0 auto;padding:clamp(14px,4vw,42px)}header,p{line-height:1.55}
h1{margin:.3em 0;font-size:clamp(1.9rem,5vw,3rem);letter-spacing:-.035em}
h2{margin:0 0 4px}.eyebrow{font-size:.8rem;font-weight:750;letter-spacing:.09em;color:#087568}
.cards{display:grid;grid-template-columns:1.6fr 1fr;gap:14px;align-items:start;margin-top:22px}
section{padding:20px;background:white;border:1px solid #d4e5df;border-radius:16px}
label{display:block;margin:16px 0 5px;font-weight:700}select{width:100%;padding:11px;background:#fff;font:inherit;color:inherit;border:1px solid #a9c4bc;border-radius:8px}
a,.link{color:#076b5f}button,.cta{background:#087568;color:#fff;font:inherit;font-weight:700;border:0;border-radius:9px;padding:12px 16px;display:inline-block;text-decoration:none;cursor:pointer}
button{margin-top:12px}.msg{font-size:.94rem;color:#414f4c}.note{background:#eef6f3;padding:10px 13px;border-radius:8px}.quiet{font-size:.85rem}.downloads{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.secondary{background:white;border:1px solid #accac0;color:#076b5f}.download-label{font-size:.9rem;margin:12px 0 5px}
@media(max-width:650px){.cards{grid-template-columns:1fr}.cta{width:100%;text-align:center}}
</style>
<body><header><a href="/">Kembali ke CikguLaju</a><p class="eyebrow">{% if live %}RUANG GURU{% else %}RUANG SEMAKAN ADMIN{% endif %}</p><h1>Transisi Tahun 1</h1>
<p>Muat turun RPH dan bahan secara berasingan, atau simpan satu pakej lengkap.</p></header>
<main class="cards"><section aria-labelledby="pdp"><h2 id="pdp">Ikut PdP</h2>
<form method="get" id="pick">
<label for="phase">Fasa</label><select name="fasa" id="phase">{% for p in phases %}<option{% if p==phase %} selected{% endif %}>{{p}}</option>{% endfor %}</select>
<label for="theme">Tema</label><select name="tema" id="theme">{% for t in themes %}<option{% if t==theme %} selected{% endif %}>{{t}}</option>{% endfor %}</select>
<label for="title">Tajuk PdP</label><select name="tajuk" id="title"><option value="">Pilih tajuk</option>{% for row in items %}<option value="{{row.file}}"{% if selected and row.file==selected.file %} selected{% endif %}>PdP {{ "%03d"|format(row.pdp_no) }} · {{row.title}}</option>{% endfor %}</select>
<button type="submit">Lihat bahan</button>
</form>
{% if selected %}<div class="note"><p><strong>{{selected.title}}</strong> · {{selected.minutes}} minit{% if selected.minutes==60 %} (dua waktu){% endif %}</p>
<p class="msg">RPH Word dan PDF · {% if selected.worksheets %}Lembaran hlm. {{selected.worksheets|join(', ')}} · {% else %}Amali/lisan: tiada lembaran diwajibkan · {% endif %}Templat BBM {{selected.templates|join(', ')}}</p>
{% if selected_ready %}
<h3 class="download-label">Rancangan Pengajaran Harian</h3><div class="downloads">
{% for code,label in parts if code.startswith('rph-') %}
<a class="cta" href="{{url_for('transisi_review.single', fasa=phase,tema=theme,tajuk=selected.file,bahan=code)}}">{{label}}</a>
{% endfor %}</div>
<h3 class="download-label">Bahan PdP</h3><div class="downloads">
{% for code,label in parts if not code.startswith('rph-') %}
<a class="cta secondary" href="{{url_for('transisi_review.single', fasa=phase,tema=theme,tajuk=selected.file,bahan=code)}}">{{label}}</a>
{% endfor %}</div>
{% else %}<p class="msg">Fail tajuk belum tersedia.</p>{% endif %}</div>{% endif %}
</section><section aria-labelledby="all"><h2 id="all">Simpan semua bahan</h2>
<p>Modul murid, semua RPH, panduan guru dan templat BBM.</p>
{% if full_ready %}<a class="cta" href="{{url_for('transisi_review.full')}}">Muat Turun Semua (ZIP)</a>{% else %}<p class="msg">Pakej lengkap belum tersedia untuk semakan.</p>{% endif %}
{% if bank_ready %}<p><a href="{{url_for('transisi_review.bank')}}">Bank templat klik &amp; cetak (PDF)</a></p>{% endif %}
{% if not live %}<p class="quiet">Fail semakan. Belum dibuka kepada guru.</p>{% endif %}</section></main>
<script nonce="{{nonce}}">
const form=document.getElementById("pick"), phase=document.getElementById("phase"), theme=document.getElementById("theme"), title=document.getElementById("title");
phase.addEventListener("change",()=>{theme.disabled=true;title.disabled=true;form.requestSubmit();});
theme.addEventListener("change",()=>{title.disabled=true;form.requestSubmit();});
title.addEventListener("change",()=>form.requestSubmit());
</script></body></html>"""

def install(app, check_admin=None, check_paid=None):
    """Register the menu against existing verified admin sessions."""
    check = check_admin or _admin_status
    paid = check_paid or _paid_status
    def live():
        return os.environ.get(LIVE_FLAG) == "1"
    bp = Blueprint("transisi_review", __name__)
    from web import transisi_sk_133 as sk133
    sk133.register(bp, paid, check)
    def authorised():
        if live():
            return paid()
        if os.environ.get(FLAG) != "1":
            return 404
        return check()
    def ready(root, filename, expected=None):
        if root is None:
            return filename in _release_manifest()[1]
        try:
            _asset(root, filename, expected)
            return True
        except OSError:
            return False
    def context():
        status = authorised()
        if status != 200:
            abort(status)
        try:
            if live():
                return None, _release_manifest()[0]
            root = _root()
            return root, _catalog(root)
        except (ValueError, OSError, KeyError, TypeError):
            abort(503, "Katalog semakan Transisi belum tersedia.")
    @bp.after_request
    def headers(r):
        r.headers.update({"Cache-Control":"private, no-store","Vary":"Cookie","X-Content-Type-Options":"nosniff"})
        return r
    @bp.get("/assets/transisi-panel.js")
    def panel_asset():
        return send_file(PANEL_ASSET, mimetype="application/javascript", conditional=True)

    @bp.get("/assets/transisi-teacher-fields.js")
    def teacher_fields_asset():
        return send_file(PANEL_ASSET.with_name("transisi-teacher-fields.js"),
                         mimetype="application/javascript", conditional=True)

    @bp.get(BASE)
    def menu():
        if not request.args and live() and authorised() == 200 and sk133.published():
            return redirect(PANEL_PATH)
        started = perf_counter()
        root, rows = context()
        checked = perf_counter()
        phase = request.args.get("fasa") or PHASES[0]
        if phase not in PHASES: abort(400)
        themes = list(dict.fromkeys(x["theme"] for x in rows.values() if x["phase"]==phase))
        theme = request.args.get("tema") or themes[0]
        if theme not in themes: abort(400)
        items = [x for x in rows.values() if x["phase"]==phase and x["theme"]==theme]
        chosen = request.args.get("tajuk", "")
        selected = rows.get(chosen)
        if chosen and selected not in items: abort(400)
        nonce = token_urlsafe(24)
        body = render_template_string(PAGE, nonce=nonce, phases=PHASES, phase=phase, themes=themes,
            theme=theme, items=items, selected=selected, live=live(),
            parts=_parts(selected) if selected else [],
            selected_ready=bool(selected and ready(root,selected["file"],selected["bytes"])),
            full_ready=(root is not None and ready(root,FULL)),bank_ready=(root is not None and ready(root,BANK)))
        ans=Response(body,mimetype="text/html")
        rendered = perf_counter()
        ans.headers["Server-Timing"] = (
            f"transisi_check;dur={(checked-started)*1000:.1f}, "
            f"transisi_html;dur={(rendered-checked)*1000:.1f}")
        ans.headers["Content-Security-Policy"] = (
            f"default-src 'none'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}';"
            " base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        return ans
    def serve(root, f, size=None, mime="application/zip"):
        if root is None:
            try:
                body = _verified_blob(f)
            except (OSError,ValueError,KeyError):
                abort(503, "Bahan Transisi belum dapat dimuat turun. Sila cuba semula.")
            return send_file(BytesIO(body), mimetype=mime, as_attachment=True,
                             download_name=Path(f).name, conditional=False)
        try:
            selected = _asset(root,f,size)
        except OSError:
            abort(404)
        return send_file(selected, mimetype=mime, as_attachment=True, download_name=selected.name, max_age=0)
    @bp.get(BASE+"/muat-turun-pdp")
    def single():
        root, rows = context()
        keys = {"fasa","tema","tajuk"}
        if set(request.args) not in (keys, keys|{"bahan"}) or any(len(request.args.getlist(k))!=1 for k in request.args):
            abort(400)
        x = rows.get(request.args["tajuk"])
        if not x or (x["phase"],x["theme"]) != (request.args["fasa"],request.args["tema"]):
            abort(404)
        part = request.args.get("bahan")
        if part is None:
            return redirect(url_for("transisi_review.menu", fasa=x["phase"], tema=x["theme"], tajuk=x["file"]))
        if part not in {name for name,_ in _parts(x)}:
            abort(404)
        _, name, mime, suffix = PARTS[part]
        try:
            raw = (_verified_blob(x["file"]) if root is None
                   else _asset(root,x["file"],x["bytes"]).read_bytes())
            body = _member(raw,name)
        except FileNotFoundError:
            abort(404)
        except (OSError,ValueError,KeyError,BadZipFile,RuntimeError):
            abort(503, "Bahan Transisi belum dapat dimuat turun. Sila cuba semula.")
        return send_file(BytesIO(body), mimetype=mime, as_attachment=True,
                         download_name=f"{Path(x['file']).stem}-{suffix}", conditional=False)
    @bp.get(BASE+"/muat-turun-semua")
    def full():
        root, _ = context()
        if root is None:
            abort(404)  # The legacy whole package includes the full pupil module.
        return serve(root,FULL)
    @bp.get(BASE+"/bank-templat")
    def bank():
        root, _ = context()
        if root is None:
            abort(404)
        return serve(root,BANK,mime="application/pdf")
    @bp.get(BASE+"/status")
    def release_status():
        if not live(): abort(404)
        try:
            rows,_ = _release_manifest()
        except (ValueError,OSError,KeyError,TypeError):
            abort(503)
        return {"release":RELEASE,"eligible_downloads":len(rows),"access":"verified-paid","download_mode":"separate"}
    app.register_blueprint(bp)
    source = app.view_functions.get("preview")
    if source is None:
        return
    @wraps(source)
    def preview_with_menu(*args, **kwargs):
        original = make_response(source(*args, **kwargs))
        if request.method != "GET" or original.status_code != 200:
            return original
        access = authorised()
        if access != 200:
            if not live() or access not in (403, 503):
                return original
            # Show a locked menu on the signed-in workspace without sending catalogue data.
            original.direct_passthrough = False
            old = original.get_data(as_text=True)
            anchor = next((a for a in (NAV_LINK_ANCHOR, NAV_ANCHOR) if old.count(a) == 1), None)
            if anchor is not None and 'id="view-transisi"' in old:
                state = "denied" if access == 403 else "unavailable"
                link = PANEL_LINK.replace('data-web-view=', f'data-menu-access="{state}" data-web-view=', 1)
                original.set_data(old.replace(anchor, link + anchor, 1))
                original.headers.pop("ETag", None)
                original.headers.pop("Last-Modified", None)
                original.headers.update({"Vary": "Cookie", "Cache-Control": "private, no-store"})
            return original
        sk_preview = request.args.get("edisi") == "semakan" and check() == 200
        sk_ready = live() and (sk_preview or sk133.published())
        try:
            if live():
                rows, assets = _release_manifest()
            else:
                _catalog(_root())
        except (ValueError,OSError,KeyError,TypeError):
            return original
        original.direct_passthrough=False
        old=original.get_data(as_text=True)
        anchor = next((candidate for candidate in (NAV_LINK_ANCHOR, NAV_ANCHOR)
                       if old.count(candidate) == 1), None)
        if anchor is not None:
            if live() and '</body>' in old and 'id="view-transisi"' in old:
                # Labels and opaque catalogue keys only; access and storage
                # verification stay on the existing download endpoints.
                panel_data = {
                    "phases": PHASES, "menu": PANEL_PATH,
                    "download": url_for("transisi_review.single"),
                    "full": None,
                    "bank": None,
                    "rows": [{**{key: x[key] for key in (
                        "file", "phase", "theme", "title", "minutes", "worksheets", "templates", "pdp_no")},
                        "parts": _parts(x)} for x in rows.values()],
                }
                if sk_ready:
                    panel_data = sk133.panel(preview=sk_preview)
                payload = (
                    '<script type="application/json" id="transisi-panel-data">'
                    + str(htmlsafe_json_dumps(panel_data, separators=(",", ":")))
                    + '</script><script src="/assets/transisi-teacher-fields.js?v=jana-bahan-20261213" defer></script>'
                    + '<script src="/assets/transisi-panel.js?v=sk133-jana-bahan-20261213" defer></script>'
                )
                page = old.replace(anchor, PANEL_LINK + anchor, 1)
                page = page.replace("</body>", payload + "</body>", 1)
            else:
                page = old.replace(anchor, NAV_LINK + anchor, 1)
            original.set_data(page)
            original.headers.pop("ETag",None)
            original.headers.pop("Last-Modified",None)
            original.headers["Vary"]="Cookie"
            original.headers["Cache-Control"]="private, no-store"
        return original
    app.view_functions["preview"] = preview_with_menu



