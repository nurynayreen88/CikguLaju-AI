"""Private teacher workbench: structured records and Word exports.
Existing RPH, e-RPH, and PBD remain on their existing entitlement paths.
"""
import json
import os
from datetime import date
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from uuid import UUID, uuid4
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED
from flask import Blueprint, jsonify, request, send_file
from web.teacher_profile_routes import _auth, _body
from web.teacher_profile_store import ProfileValidation
from web.kp2027_math_canary_web import _settings, _headers, _NoRedirects

bp = Blueprint("teacher_workspace", __name__)
ROOT = Path(__file__).resolve().parents[1] / "web_v1_static_preview"
TYPES = {
    "relief": ("RPH Ganti", ["Kelas / mata pelajaran", "Masa", "Objektif aktiviti", "Aktiviti guru dan murid", "Bahan / penilaian"]),
    "intervention": ("Rekod Intervensi", ["Kelas / kod murid", "Keperluan pembelajaran", "Sasaran", "Intervensi", "Evidens dan hasil", "Susulan"]),
    "report": ("Laporan Program", ["Penganjur / tempat", "Objektif", "Peserta", "Pelaksanaan", "Hasil", "Cadangan penambahbaikan"]),
    "minutes": ("Minit Mesyuarat", ["Masa / tempat", "Pengerusi", "Kehadiran", "Agenda dan perbincangan", "Keputusan", "Tindakan / pegawai / tarikh akhir"]),
    "proposal": ("Kertas Kerja", ["Latar belakang", "Objektif", "Sasaran / tempat / masa", "Jawatankuasa", "Tentatif", "Anggaran belanjawan", "Penutup"]),
    "calendar": ("Takwim Guru", ["Masa / lokasi", "Butiran aktiviti", "Persediaan"]),
    "panel": ("Pengurusan Panitia", ["Panitia", "Agenda / dokumen rujukan", "Tindakan", "Pegawai bertanggungjawab", "Evidens / susulan"]),
    "cocurricular": ("Rekod Kokurikulum", ["Unit / masa / tempat", "Kehadiran (bilangan atau kod murid)", "Aktiviti", "Pencapaian", "Susulan"]),
    "certificate": ("Sijil", ["Nama sekolah / penganjur", "Pengiktirafan", "Nama penerima (seorang setiap baris)", "Penandatangan / jawatan"]),
}
STATUSES = ("draft","pending","done")
FIELDS = "id,version,kind,title,event_date,status,details"
TABLE = "web_teacher_workspace_records"

@bp.after_request
def private(response):
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

def invalid(message, code=400):
    return jsonify(error=message), code

def can_manage(account):
    # Default is paid; never silently allocate a new free-generation allowance.
    if not isinstance(account,dict) or account.get("authenticated") is not True:
        return False
    if os.environ.get("CIKGULAJU_TEACHER_TASK_ACCESS","paid")=="free":
        return True
    from web.teacher_profile_routes import _can_read_timetable
    return _can_read_timetable(account)

def management_auth():
    conf,account,err=_auth(return_account=True)
    if err is not None:return conf,None,err
    if not can_manage(account):
        return conf,None,invalid("Pengurusan Tugas Guru memerlukan akses Rakan Pembangun atau langganan aktif.",403)
    return conf,account["telegram_user_id"],None

def uid(value):
    return str(UUID(value))

def clean_text(value, limit, required=False):
    if not isinstance(value,str):
        raise ValueError()
    value=value.strip()
    if len(value)>limit or (required and not value) or any((ord(c)<32 and c not in "\n\t\r") or 0xD800<=ord(c)<=0xDFFF or ord(c) in (0xFFFE,0xFFFF) for c in value):
        raise ValueError()
    return value

def clean(data):
    if not isinstance(data,dict) or set(data)!={"kind","title","event_date","status","details"}:
        raise ValueError()
    kind=data["kind"]
    if not isinstance(kind,str) or kind not in TYPES or data["status"] not in STATUSES:
        raise ValueError()
    day=date.fromisoformat(data["event_date"])
    if day.isoformat()!=data["event_date"] or not 2000<=day.year<=2100:
        raise ValueError()
    details=data["details"]
    labels=TYPES[kind][1]
    if not isinstance(details,list) or len(details)!=len(labels):
        raise ValueError()
    details=[clean_text(v, 4000) for v in details]
    if kind=="certificate":
        names=[n.strip() for n in details[2].splitlines() if n.strip()]
        if len(names)>100 or any(len(n)>120 for n in names):
            raise ValueError()
    return {"kind":kind,"title":clean_text(data["title"],200,True),"event_date":day.isoformat(),"status":data["status"],"details":details}

def store(conf, owner, method, query, payload=None):
    if type(owner) is not int or owner<=0:
        raise ValueError()
    url,key=_settings(conf)
    query={**query,"teacher_id":"eq."+str(owner),"select":FIELDS}
    if method=="POST":
        payload={**payload,"teacher_id":owner}
    headers={**_headers(key),"Content-Type":"application/json","Prefer":"return=representation"}
    req=Request(url+"/rest/v1/"+TABLE+"?"+urlencode(query),headers=headers,method=method,
                data=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None)
    with build_opener(_NoRedirects()).open(req,timeout=10) as response:
        raw=response.read(2_000_001)
    if len(raw)>2_000_000:
        raise ValueError()
    rows=json.loads(raw)
    if not isinstance(rows,list):
        raise ValueError()
    return rows

@bp.get("/api/web/teacher-workspace/templates")
def templates():
    _,account,err=_auth(return_account=True)
    if err is not None:return err
    return jsonify(types=TYPES,can_manage=can_manage(account))

@bp.get("/api/web/teacher-workspace/pbd-count")
def pbd_count():
    conf,owner,err=_auth()
    if err is not None:return err
    try:
        day=date.fromisoformat(request.args.get("date",""))
        if not 2000<=day.year<=2100:raise ValueError()
    except ValueError:return invalid("Tarikh tidak sah.")
    try:
        from web.pbd_store import request_rows, RECORDS
        rows=request_rows(conf,owner,RECORDS,"GET",{"select":"id","record_date":"eq."+day.isoformat(),"limit":"1000"})
        return jsonify(count=len(rows),more=len(rows)==1000)
    except Exception:return invalid("Bilangan PBD belum dapat disahkan.",503)

@bp.get("/api/web/teacher-workspace/records")
def records():
    conf,owner,err=_auth()
    if err is not None:return err
    try:
        filters={"order":"event_date.desc,id.desc","limit":"51"}
        if set(request.args)-{"kind","date","page"}:raise ValueError()
        kind=request.args.get("kind")
        if kind:
            if kind not in TYPES:raise ValueError()
            filters["kind"]="eq."+kind
        day=request.args.get("date")
        if day:
            if date.fromisoformat(day).isoformat()!=day:raise ValueError()
            filters["event_date"]="eq."+day
        page=int(request.args.get("page","1"))
        if not 1<=page<=1000:raise ValueError()
        filters["offset"]=str((page-1)*50)
    except (ValueError,TypeError):return invalid("Pilihan penapis tidak sah.")
    try:
        rows=store(conf,owner,"GET",filters)
        return jsonify(items=rows[:50],more=len(rows)>50)
    except Exception:return invalid("Storan tugas guru belum dapat diakses.",503)

@bp.post("/api/web/teacher-workspace/records")
@bp.put("/api/web/teacher-workspace/records/<record_id>")
def save(record_id=None):
    conf,owner,err=management_auth()
    if err is not None:return err
    try:
        payload=clean(_body(limit=130000))
        filters={}
        if record_id is not None:
            filters={"id":"eq."+uid(record_id),"version":"eq."+uid(request.headers.get("X-Record-Version",""))}
        else:
            payload["id"]=str(uuid4())
        payload["version"]=str(uuid4())
    except (ValueError,TypeError,AttributeError,ProfileValidation):
        return invalid("Semak maklumat, tarikh dan panjang medan.")
    try:
        rows=store(conf,owner,"PATCH" if record_id else "POST",filters,payload)
        if len(rows)!=1:return invalid("Rekod telah berubah atau tidak tersedia. Muat semula.",409)
        return jsonify(item=rows[0]),200 if record_id else 201
    except Exception:return invalid("Rekod belum dapat disimpan. Cuba lagi.",503)

def paragraph(value, *, bold=False, centered=False, size=22):
    align='<w:pPr><w:jc w:val="center"/></w:pPr>' if centered else ""
    runs='<w:br/>'.join('<w:t xml:space="preserve">'+escape(line)+'</w:t>' for line in str(value).split("\n"))
    return f'<w:p>{align}<w:r><w:rPr>{"<w:b/>" if bold else ""}<w:sz w:val="{size}"/></w:rPr>{runs}</w:r></w:p>'

def word_document(record):
    kind=record["kind"]
    name,labels=TYPES[kind]
    values=record["details"]
    if kind=="certificate":
        names=[n.strip() for n in values[2].splitlines() if n.strip()]
        if not names or not values[0] or not values[1] or not values[3]:raise ValueError()
        pages=[]
        for recipient in names:
            pages.append(paragraph(values[0],bold=True,centered=True,size=28)+paragraph("SIJIL",bold=True,centered=True,size=56)+paragraph(record["title"],bold=True,centered=True,size=32)+paragraph("Dengan ini mengiktiraf",centered=True)+paragraph(recipient,bold=True,centered=True,size=42)+paragraph(values[1],centered=True,size=26)+paragraph(record["event_date"],centered=True)+paragraph(values[3],centered=True))
        body='<w:p><w:r><w:br w:type="page"/></w:r></w:p>'.join(pages)
        page='<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
    else:
        body=paragraph(name.upper(),bold=True,centered=True,size=32)+paragraph(record["title"],bold=True,centered=True,size=26)+paragraph("Tarikh: "+record["event_date"])
        for label,value in zip(labels,values):
            body+=paragraph(label,bold=True)+paragraph(value)
        page='<w:pgSz w:w="11906" w:h="16838"/>'
    body+='<w:sectPr>'+page+'<w:pgMar w:top="1440" w:bottom="1440" w:left="1440" w:right="1440"/></w:sectPr>'
    out=BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+body+'</w:body></w:document>')
    out.seek(0)
    return out

@bp.get("/api/web/teacher-workspace/records/<record_id>/word")
def export(record_id):
    conf,owner,err=management_auth()
    if err is not None:return err
    try:
        record_id=uid(record_id)
    except (ValueError,TypeError):return invalid("Rekod tidak sah.")
    try:
        rows=store(conf,owner,"GET",{"id":"eq."+record_id,"limit":"1"})
        if not rows:return invalid("Rekod tidak tersedia.",404)
        document=word_document(rows[0])
    except ValueError:return invalid("Lengkapkan medan dokumen terlebih dahulu.")
    except Exception:return invalid("Dokumen belum dapat disediakan.",503)
    return send_file(document,as_attachment=True,download_name=rows[0]["kind"]+"_CikguLaju.docx",mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

@bp.get("/assets/teacher-workspace.js")
@bp.get("/assets/teacher-workspace.css")
def asset():
    return send_file(ROOT / request.path.rsplit("/",1)[-1],conditional=True)

def install(app):
    app.register_blueprint(bp)
    # Extend the current HTML shell without replacing other development streams.
    original=app.view_functions["preview"]
    def teacher_home():
        response=app.make_response(original())
        if response.status_code!=200 or response.mimetype!="text/html":return response
        response.direct_passthrough=False
        page=response.get_data(as_text=True)
        updated=extend_page(page)
        if updated!=page:
            response.set_data(updated)
            response.headers.pop("ETag",None)
            response.headers.pop("Last-Modified",None)
        return response
    app.view_functions["preview"]=teacher_home

def extend_page(page):
    replacements=[
        ('<nav class="sidebar-menu" aria-label="Menu utama">','<nav class="sidebar-menu" aria-label="Menu utama">\n<a class="sidebar-tab" data-web-view="teacher-tasks" aria-controls="view-teacher-tasks" href="/menu/tugas-guru" data-page-title="Pengurusan Tugas Guru">📋 Pengurusan Tugas Guru</a>'),
        ('<section id="view-guide" class="app-view"',(ROOT/"teacher-workspace.html").read_text(encoding="utf-8")+'\n<section id="view-guide" class="app-view"'),
        ('const webViews=new Map([[','const webViews=new Map([["daily-dashboard","view-daily-dashboard"],["teacher-tasks","view-teacher-tasks"],['),
        ('<div class="sidebar-more-list">','<div class="sidebar-more-list">\n<a class="sidebar-tab" data-web-view="daily-dashboard" aria-controls="view-daily-dashboard" href="/menu/dashboard-harian" data-page-title="Dashboard Harian">🏠 Dashboard Harian</a>'),
        ('</head>','<link rel="stylesheet" href="/assets/teacher-workspace.css?v=20261205"></head>'),
        ('</body>','<script src="/assets/teacher-workspace.js?v=20261205"></script></body>'),
        ('if(name==="account")window.cikgulajuProgressLoad?.();','if(name==="account")window.cikgulajuProgressLoad?.();\n if(name==="daily-dashboard")window.teacherDashboardLoad?.();\n if(name==="teacher-tasks")window.teacherTasksLoad?.();'),
    ]
    if any(page.count(old)!=1 for old,_ in replacements):
        return page
    for old,new in replacements:page=page.replace(old,new,1)
    return page
