"""Admin-only preview of the 87 audited core RPH. Not a teacher catalogue."""
import csv
from functools import lru_cache
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import os
from zipfile import BadZipFile, ZipFile

from flask import Blueprint, abort, render_template_string, request, send_file, url_for

FLAG = "CIKGULAJU_KP2027_BC_SJKC_REVIEW_ENABLED"
ARCHIVE = "CIKGULAJU_KP2027_BC_SJKC_REVIEW_ARCHIVE"
ARCHIVE_SHA = "e665c54b0ab2ab0a96079188e468a63aea05c3e0263b2b0946b21e021ef6cafe"
ARCHIVE_SIZE = 11758130
BASE = "/admin/semakan/kp2027/bahasa-cina-sjkc-tahun-1"
MIME = {"docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf":"application/pdf"}
RPT = "RPT/RPT-Cadangan-199"
INDEX = "Padanan 87 RPH teras.csv"

def member_name(lesson, fmt):
    return f"{'Word' if fmt == 'docx' else 'PDF'}/Teras-{lesson:03d}.{fmt}"

@lru_cache(maxsize=1)
def _archive(path):
    with Path(path).open("rb") as f:
        raw = f.read(ARCHIVE_SIZE + 1)
    if len(raw) != ARCHIVE_SIZE or sha256(raw).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Archive does not match reviewed version")
    with ZipFile(BytesIO(raw)) as z:
        expected = {INDEX,"Buka semakan.html",*(RPT+"."+fmt for fmt in MIME),
                    *(member_name(n, fmt) for n in range(1,88) for fmt in MIME)}
        names = z.namelist()
        if len(names) != 178 or set(names) != expected:
            raise ValueError("Unexpected archive inventory")
        rows = tuple(csv.DictReader(StringIO(z.read(INDEX).decode("utf-8-sig"))))
    if tuple(int(r["ID teras"]) for r in rows) != tuple(range(1,88)):
        raise ValueError("Unexpected lesson IDs")
    if sorted({int(r["Unit"]) for r in rows}) != list(range(1,22)):
        raise ValueError("Unexpected units")
    if any("4.3.1" in r["SP"].split(", ") and r["Separuh tahun cadangan"] != "2" for r in rows):
        raise ValueError("Second-half-only standard")
    return raw, rows

def _load():
    try:
        return _archive(os.environ[ARCHIVE])
    except (OSError, KeyError, TypeError, ValueError, BadZipFile):
        abort(503, description="Pakej semakan belum tersedia.")

PAGE = """<!doctype html>
<html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Semakan Bahasa Cina SJKC · CikguLaju</title>
<style>
body{font:16px system-ui;color:#10223b;background:#f3f6fa;margin:auto;max-width:980px;padding:1rem}
section,header{background:white;border:1px solid #d9e0ec;padding:1rem;border-radius:12px;margin-bottom:1rem}
h1{font-size:clamp(1.5rem,5vw,2rem)}a{color:#134c8d}select,button{font:inherit;padding:.5rem;max-width:100%}
ul{padding-left:1.25rem}li{margin:.75rem 0}small{color:#36475d}.links a{display:inline-block;padding:.35rem .55rem}
</style>
<main><header><small>SEMAKAN ADMIN · BUKAN KATALOG GURU</small><h1>Bahasa Cina SJKC Tahun 1</h1>
<p>87 RPH teras dalam 21 unit <span lang="zh">语航家</span>. Padanan Buku Aktiviti dan audio rasmi belum disahkan.</p>
<p><strong>RPT:</strong> 199 sesi cadangan untuk A/B, bukan agihan rasmi. 87 RPH di sini ialah bahagian terasnya.</p>
<p class="links"><a href="{{ url_for('.rpt',fmt='docx') }}">RPT Word</a><a href="{{ url_for('.rpt',fmt='pdf') }}">RPT PDF</a></p>
<form method="get" action="{{ url_for('.review') }}"><label for="unit">Unit</label>
<select id="unit" name="unit"><option value="0">Semua unit</option>
{% for n, name in units.items() %}<option value="{{ n }}"{% if unit==n %} selected{% endif %}>{{ n }} · {{ name }}</option>{% endfor %}
</select> <button>Tunjukkan</button></form></header>
<section><h2>{{ rows|length }} RPH teras</h2><ul>
{% for r in rows %}<li><strong lang="zh">{{ r['Tajuk'] }}</strong><br>
<small>Unit {{ r['Unit'] }} · Buku teks hlm. {{ r['Buku teks (hlm. cetak)'] }} · SP {{ r['SP'] }}
{% if r['Catatan'] %}<br>{{ r['Catatan'] }}{% endif %}</small><br>
<span class="links"><a href="{{ url_for('.document',lesson=r['ID teras']|int,fmt='docx') }}">Word</a>
<a href="{{ url_for('.document',lesson=r['ID teras']|int,fmt='pdf') }}">PDF</a></span></li>{% endfor %}
</ul></section></main></html>"""

def create_blueprint():
    from web.admin_usage_web import allowed_admin_ids
    from web.teacher_profile_routes import _auth
    bp = Blueprint("kp2027_bc_sjkc_admin_review", __name__)

    @bp.before_request
    def require_admin():
        if os.getenv(FLAG) != "1":
            abort(404)
        _, uid, error = _auth()
        if error is not None:
            return error
        if type(uid) is not int or uid <= 0 or uid not in allowed_admin_ids():
            abort(403)

    @bp.after_request
    def private_headers(response):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Vary"] = "Cookie"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        return response

    @bp.get(BASE)
    def review():
        values = request.args.getlist("unit")
        if set(request.args)-{"unit"} or len(values)>1 or values and values[0] not in {str(i) for i in range(22)}:
            abort(400)
        unit = int(values[0]) if values else 0
        _, rows = _load()
        units = {int(r["Unit"]):r["Nama unit"] for r in rows}
        return render_template_string(PAGE, units=units, unit=unit,
            rows=[r for r in rows if not unit or int(r["Unit"])==unit])

    def send(name, fmt, filename):
        raw, _ = _load()
        with ZipFile(BytesIO(raw)) as z:
            data = z.read(name)
        response = send_file(BytesIO(data), mimetype=MIME[fmt],
                             as_attachment=True, download_name=filename, conditional=False)
        response.headers["X-RPH-QA-Status"] = "DRAFT-HOLD"
        return response

    @bp.get(BASE+"/rph/<int:lesson>/<fmt>")
    def document(lesson, fmt):
        if not 1<=lesson<=87 or fmt not in MIME or request.args:
            abort(404)
        return send(member_name(lesson,fmt), fmt, f"RPH_BC_SJKC_T1_Teras-{lesson:03d}_SEMAKAN.{fmt}")

    @bp.get(BASE+"/rpt/<fmt>")
    def rpt(fmt):
        if fmt not in MIME or request.args:
            abort(404)
        return send(RPT+"."+fmt, fmt, "RPT_BC_SJKC_T1_199-CADANGAN."+fmt)

    return bp
