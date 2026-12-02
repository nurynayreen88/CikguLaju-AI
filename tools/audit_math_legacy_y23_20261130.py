"""Read-only audit of ordinary mainstream SK Maths Y2/Y3, never DPK."""
import argparse, hashlib, json, os, subprocess, re
from pathlib import Path
from io import BytesIO
import fitz
from docx import Document
from flask import Flask
from tools.bm_native_v26_navigation_audit import database

PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"
ROUTE="/internal/rph/v1/sequence"
AUTH="ci-only-math-legacy-audit-"+"a"*48

def inspect(data,fmt):
    if fmt=="word":
        doc=Document(BytesIO(data))
        parts=[p.text for p in doc.paragraphs]
        for t in doc.tables:
            for row in t.rows:
                seen=set()
                for cell in row.cells:
                    if cell._tc not in seen:
                        seen.add(cell._tc)
                        parts.append(cell.text)
        return " ".join(parts),None
    with fitz.open(stream=data,filetype="pdf") as pdf:
        return " ".join(p.get_text() for p in pdf),len(pdf) == 1 and all(abs(p.rect.width-595.28)<2 and abs(p.rect.height-841.89)<2 for p in pdf)

def premium_header_ok(data,fmt):
    """Require a single table and teacher left, subject/year regular right."""
    if fmt=="word":
        doc=Document(BytesIO(data))
        if len(doc.tables)!=1 or len(doc.tables[0].columns)!=3:return False
        table=doc.tables[0]
        left,right=table.cell(0,0),table.cell(0,2)
        return (table.cell(0,1)._tc is left._tc
                and [p.text.split("\t",1)[0] for p in left.paragraphs]==["Kelas","Tarikh","Hari","Masa","Bilangan Murid"]
                and "\nHari\tIsnin" in left.text
                and right.text.startswith("Mata Pelajaran\tMatematik\nTahun/Tingkatan\tTahun 2")
                and len(right.paragraphs)==2 and table.cell(1,0).text=="Tajuk"
                and bool(table.cell(1,1).text.strip())
                and all(p.runs[2].bold is False and p.runs[2].font.size is not None and abs(p.runs[2].font.size.pt-11)<0.01 for p in right.paragraphs)
                and any(p.text.casefold()=="rancangan pengajaran harian" and p.alignment==1 for p in doc.paragraphs))
    with fitz.open(stream=data,filetype="pdf") as pdf:
        if len(pdf)!=1:return False
        page=pdf[0]
        spans=[s for b in page.get_text("dict")["blocks"] for l in b.get("lines",[]) for s in l["spans"] if s["bbox"][1]<160]
        def rects(label):return [fitz.Rect(s["bbox"]) for s in spans if s["text"].strip()==label]
        fields=[rects(k) for k in ("Kelas","Tarikh","Hari","Masa","Bilangan Murid")]
        subject=rects("Mata Pelajaran");year=rects("Tahun/Tingkatan")
        if not subject or not year or not all(fields):return False
        first=[f[0] for f in fields]
        boundary=min(subject[0].x0,year[0].x0)
        if not all(r.x1<boundary for r in first) or not all(x.y0<y.y0 for x,y in zip(first,first[1:])):return False
        if not any(r.x1<boundary and abs(r.y0-first[2].y0)<5 for r in rects("Isnin")):return False
        return all(any(s["text"].strip()==label and s["bbox"][0]>boundary and abs(s["size"]-11)<0.2 and not s["flags"]&16 for s in spans) for label in ("Matematik","Tahun 2"))


EXPECTED_SK={
    "MT2-PDP-003":"1.2 Menulis nombor",
    "MT2-PDP-012":"1.5 Menganggar",
    "MT3-PDP-001":"1.1 Nilai nombor",
    "MT3-PDP-002":"1.1 Nilai nombor",
    "MT2-PDP-088":"6.2 Jisim",
    "MT2-PDP-089":"6.2 Jisim",
    "MT3-PDP-009":"1.1 Nilai nombor; 1.4 Nilai tempat",
    "MT3-PDP-025":"2.2 Tolak dalam lingkungan 10 000",
    "MT3-PDP-043":"3.1 Pecahan",
}

def check_corrected_sk(text,lesson):
    if lesson not in EXPECTED_SK:
        return True
    folded=" ".join(text.casefold().split())
    match=re.search(r"standard kandungan\s*[:]?\s*(.*?)\s*standard pembelajaran",folded)
    return bool(match and match.group(1).rstrip(".").strip()==EXPECTED_SK[lesson].casefold())

def check_corrected_sp(text, lesson, mappings):
    """Check exact newly reviewed descriptive SP in each of the three print paths."""
    mapping=next((m for m in mappings if m["lesson_id"]==lesson and "proposed_sk_label" in m),None)
    if mapping is None:
        return True
    folded=" ".join(text.casefold().split())
    match=re.search(r"standard pembelajaran\s*[:]?\s*(.*?)\s*objektif pembelajaran",folded)
    expected=mapping["proposed_sp_description"]
    if ";" not in mapping["proposed_sp"]:
        expected=mapping["proposed_sp"]+" "+expected
    return bool(match and match.group(1).rstrip(".").strip()==" ".join(expected.casefold().split()).rstrip("."))

def normalize_bbm(value):
    return " ".join(str(value or "").casefold().split())

def normalize_activity(value):
    # Remove only whitespace introduced at an existing hyphen on a
    # physical print line. All numeric tokens and operators stay exact.
    value = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "-", str(value or ""))
    # A PDF line break after a currency subtraction sign is not a changed operator.
    value = re.sub(r"(?<=\d)−[ \t]*\r?\n[ \t]*(?=\(?RM\d)", "−", value)
    return normalize_bbm(value)

def check_numbered_activities(text, detail):
    """Require all three headings and each exact numbered step in sequence."""
    if not detail or len(detail) != 6:
        return False
    expected=[]
    for i,(heading,body) in enumerate(zip(detail[::2],detail[1::2]),1):
        steps=[s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])|(?<=;)\s+(?=(?:[Gg]uru|[Mm]urid|[Ss]eorang|[Pp]asangan)\b)',body) if s.strip()]
        if not steps or ' '.join(' '.join(steps).split())!=' '.join(body.split()):
            return False
        expected.append(f'Aktiviti {i} – {heading} '+ ' '.join(f'{j}. {step}' for j,step in enumerate(steps,1)))
    # Match the actual title-case section labels before case folding.
    # Lowercase "penutup botol" is legitimate teaching material, not a boundary.
    matches=list(re.finditer(r'\bAktiviti Utama\s*:?\s*(.*?)\s*\bPenutup\b',text,re.S))
    return len(matches)==1 and normalize_activity(matches[0].group(1))==normalize_activity(' '.join(expected))

def displayed_sp_has_code(text,code):
    """Match roman subclauses within their own displayed parent SP only."""
    folded=normalize_bbm(text)
    match=re.search(r'standard pembelajaran\s*:?\s*(.*?)\s*objektif pembelajaran',folded)
    if not match:return False
    section=match.group(1)
    roman=re.fullmatch(r'(\d+\.\d+\.\d+)\(([ivxl]+)\)',code,re.I)
    if not roman:
        return bool(re.search(r'(?<![\d.])'+re.escape(code)+r'(?![\d.])',section))
    parent,number=roman.groups()
    for part in re.finditer(r'(?<![\d.])'+re.escape(parent)+r'(?![\d.])(?P<body>.*?)(?=\b\d+\.\d+\.\d+\b|$)',section):
        if re.search(r'\('+re.escape(number)+r'\)',part.group('body')):return True
    return False

def audit_layout_regressions():
    d=['Kira','Guru tunjuk 316. Murid membaca; guru menyemak.', 'Latih','Pasangan kira 405. Tukar peranan.', 'Nilai','Murid jawab 731, 902. Guru semak.']
    t='Aktiviti Utama\nAktiviti 1 – Kira\n1.\tGuru tunjuk 316.\n2. Murid membaca;\n3. guru menyemak.\nAktiviti 2 – Latih\n1. Pasangan kira 405.\n2. Tukar peranan.\nAktiviti 3 – Nilai\n1. Murid jawab 731, 902.\n2. Guru semak.\nPenutup'
    assert check_numbered_activities(t,d)
    assert not check_numbered_activities(t.replace('316','361'),d)
    assert not check_numbered_activities(t.replace('2. Murid membaca;',''),d)
    assert not check_numbered_activities(t.replace('3. guru','2. guru'),d)
    s='Standard Pembelajaran\n1.1.1 Menamakan nombor: (i) Membaca. (ii) Menyebut.\n1.1.2 Menentukan nilai: (iii) Membanding.\nObjektif Pembelajaran'
    assert displayed_sp_has_code(s,'1.1.1(i)') and displayed_sp_has_code(s,'1.1.1(ii)') and displayed_sp_has_code(s,'1.1.2(iii)')
    assert not displayed_sp_has_code(s,'1.1.1(iii)') and not displayed_sp_has_code(s,'1.1.2(ii)')
    assert not displayed_sp_has_code(s,'1.1.3')
    d2=['Skor','Murid guna penutup botol.', 'Baki','Murid kira RM95.20−(RM28.45).', 'Nilai','Murid jawab 7×10.']
    t2='Aktiviti Utama\nAktiviti 1 – Skor\n1. Murid guna penutup botol.\nAktiviti 2 – Baki\n1. Murid kira RM95.20−\n(RM28.45).\nAktiviti 3 – Nilai\n1. Murid jawab 7×10.\nPenutup'
    assert check_numbered_activities(t2,d2)
    assert not check_numbered_activities(t2.replace('RM28.45','RM28.46'),d2)
    assert not check_numbered_activities(t2.replace('7×10','7×11'),d2)
    print('NUMBERED_ACTIVITY_AND_COMPOUND_SP_REGRESSION_PASS',flush=True)


def check_revised_bbm(text,expected):
    match=re.search(r"bahan bantu mengajar\s*:?\s*(.*?)\s*emk\s*/\s*nilai",normalize_bbm(text))
    return bool(match and match.group(1)==normalize_bbm(expected))

def check_full_standards(text, expected):
    folded=" ".join(re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "-", text.casefold()).split())
    for label,next_label in (("STANDARD KANDUNGAN","standard pembelajaran"),("STANDARD PEMBELAJARAN","objektif pembelajaran")):
        match=re.search(label.casefold()+r"\s*:?\s*(.*?)\s*"+next_label,folded)
        if not match:
            return False
        wanted=expected[label]
        if label=="STANDARD PEMBELAJARAN":
            # The approved layout puts each separate SP on its own line.
            # For roman subclauses of the same standard, print the common
            # code and description once, retaining each numbered subclause.
            entries=[]
            prior=None
            for entry in re.split(r";\s*(?=\d+\.\d+\.\d+\b)", wanted):
                entry=entry.strip()
                sub=re.fullmatch(r"(\d+\.\d+\.\d+)\(([ivxl]+)\)\s+(.+?):\s*\(\2\)\s*(.+)",entry,re.I|re.S)
                if sub:
                    code,number,description,body=sub.groups()
                    identity=(code,description)
                    if identity!=prior:
                        entries.append(code+" "+description+":")
                    entries.append("("+number+") "+body)
                    prior=identity
                else:
                    entries.append(entry)
                    prior=None
            wanted=" ".join(entries)
        actual=match.group(1).strip().rstrip(".")
        if actual!=" ".join(wanted.casefold().split()).rstrip("."):
            print("STANDARD_MISMATCH",label,repr(actual),repr(wanted),flush=True)
            return False
    return True

def reflection_9pt(data,fmt,*,native_pdf=False):
    if fmt=="word":
        doc=Document(BytesIO(data))
        rows=[row for table in doc.tables for row in table.rows
              if row.cells[0].text.strip().casefold()=="refleksi"]
        return len(rows)==1 and all(run.font.size is not None and abs(run.font.size.pt-9)<0.01
            for cell in rows[0].cells for p in cell.paragraphs for run in p.runs if run.text.strip())
    with fitz.open(stream=data,filetype="pdf") as pdf:
        if len(pdf)!=1:
            return False
        spans=[s for b in pdf[0].get_text("dict")["blocks"] for line in b.get("lines",[]) for s in line["spans"]]
        labels=[s for s in spans if s["text"].strip().casefold()=="refleksi"]
        if len(labels)!=1:
            return False
        label=labels[0]
        body=[s for s in spans if s["bbox"][0]>label["bbox"][2] and s["bbox"][1]>=label["bbox"][1]-20 and s["bbox"][3]<pdf[0].rect.height-20 and s["text"].strip()]
        expected_size=7.75 if native_pdf else 9
        return abs(label["size"]-expected_size)<0.1 and bool(body) and all(abs(s["size"]-expected_size)<0.1 for s in body if s["bbox"][1]>=label["bbox"][1]-2)

def check_native_pdf_activities(text,detail):
    """Native writer need not insert Word's step numbering; all source steps required."""
    matches=list(re.finditer(r'\bAktiviti Utama\s*:?\s*(.*?)\s*\bPenutup\b',text,re.S))
    if len(matches)!=1:return False
    expected=" ".join(f"Aktiviti {i} – {heading} {body}" for i,(heading,body) in enumerate(zip(detail[::2],detail[1::2]),1))
    return normalize_activity(matches[0].group(1))==normalize_activity(expected) or check_numbered_activities(text,detail)

def check_native_pdf_standards(text,expected):
    if check_full_standards(text,expected):return True
    folded=normalize_bbm(text)
    for label,next_label in (("standard kandungan","standard pembelajaran"),("standard pembelajaran","objektif pembelajaran")):
        match=re.search(label+r"\s*:?\s*(.*?)\s*"+next_label,folded)
        if not match or match.group(1).strip().rstrip(".")!=normalize_bbm(expected[label.upper()]).rstrip("."):return False
    return True

def native_pdf_identity_ok(data):
    with fitz.open(stream=data,filetype="pdf") as pdf:
        if len(pdf)!=1:return False
        text=" ".join(pdf[0].get_text().casefold().split())
        return all(k in text for k in ("rancangan pengajaran harian","matematik","tahun 2","kelas","tarikh","masa","bilangan murid","tajuk"))

def check_telegram_selection(runtime, year, lesson, source, candidate, root, output):
    """Exercise the bot's own selection state and both native writers."""
    from pathlib import Path
    from unittest.mock import patch
    from uuid import uuid4
    cid = -144200002
    initial = {
        "year": f"Tahun {year}",
        "subject": "Matematik",
        "_sm2542_rows": source,
        "_sm2542_pdp_codes": [lesson],
    }
    with patch.dict(runtime.state, {cid: initial}), patch.object(
        runtime, "_temporary_auto_pack_v2386", return_value="selection_ready"
    ):
        assert runtime._math2599_auto_commit_v25169(cid, 0)=="selection_ready"
        state=dict(runtime.state[cid])
    assert "_rph_verified_display_standard_pairs" not in state
    group=[row for row in runtime._math_sk_y2_rph_rows("Tahun 2","Matematik") if row.get("pdp_sequence_code")==lesson]
    expected=candidate.full_standard_rows(root, year, group)
    # The bot sets task to rph when the teacher submits Word or PDF.
    state.update(task="rph", rph_class="2 Amanah", rph_date="01/02/2027",
                 rph_day="Isnin", rph_time="08:00 - 09:00", rph_students="30",
                 rph_teacher_reflection="Semak hasil murid.")
    source_text=runtime._inject_worksheet_differentiation_into_rph(runtime._local_rph_text(state))
    for fmt, writer, suffix in (
        ("word", runtime.create_word_file, ".docx"),
        ("pdf", runtime.create_pdf_file, ".pdf"),
    ):
        path=Path(writer(state, source_text, "qa"+uuid4().hex))
        try:
            payload=path.read_bytes()
            text, geometry=inspect(payload, fmt)
            assert (fmt=="word" or geometry) and (check_full_standards(text,expected) if fmt=="word" else check_native_pdf_standards(text,expected)), (lesson,fmt)
            assert (premium_header_ok(payload,fmt) if fmt=="word" else native_pdf_identity_ok(payload)), (lesson,fmt)
            assert "Aktiviti 1" in text, (lesson,fmt)
            (output/"telegram"/(lesson+suffix)).write_bytes(payload)
        finally:
            path.unlink(missing_ok=True)
    print("TELEGRAM_RPH_SELECTION_PASS", lesson, flush=True)


def main():
    audit_layout_regressions()
    p=argparse.ArgumentParser()
    p.add_argument("--year",type=int,choices=(2,),required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--batch-size",type=int,choices=[*range(10,111,10),111],default=111)
    a=p.parse_args()
    # Keep the proposal source pin immutable; test against either the original
    # verified native engine or the explicitly compared current live engine.
    native_pin=os.environ.get("MATH_LEGACY_QA_NATIVE_PIN",PIN)
    assert native_pin in (PIN,"b04a499a0041746069e3a7ef8e62c828316b8e4d")
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==native_pin
    a.output.mkdir(parents=True,exist_ok=True)
    from tools import run_telegram_with_curriculum_api as live
    runtime=live.telegram_runtime
    # Load the exact staging candidate, keeping the pinned native web package.
    import importlib.util
    candidate_path=Path(__file__).resolve().parents[1]/"web/math_legacy_y23_candidate_runtime.py"
    spec=importlib.util.spec_from_file_location("math_legacy_y23_candidate_runtime",candidate_path)
    candidate=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    assert candidate.PIN==PIN
    bridge_path=candidate_path.with_name("telegram_verified_sequence_rph_bridge.py")
    bridge_spec=importlib.util.spec_from_file_location("math_y2_rph_test_bridge",bridge_path)
    bridge_module=importlib.util.module_from_spec(bridge_spec)
    bridge_spec.loader.exec_module(bridge_module)
    parse_standard_codes=candidate.parse_standard_codes
    temp,path=database()
    rows=[]
    try:
        runtime.DB_PATH=str(path)
        runtime.CIKGULAJU_DB_V2600_ACTIVE=True
        allowed={f"MT2-PDP-{n:03d}" for n in range(1,a.batch_size+1)}
        names=("_math_sk_y2_rph_rows","_rph_rows","_dedup_standard_lines_v25216","create_word_file","create_pdf_file")
        original={name:getattr(runtime,name,None) for name in names}
        revisions,applied,mass_records,mapping_rehearsed=candidate.install_year2_candidate(runtime,Path(__file__).resolve().parents[1],path)
        header_path=candidate_path.with_name('math_legacy_y23_premium_header.py')
        header_spec=importlib.util.spec_from_file_location('math_legacy_y23_premium_header',header_path)
        header_module=importlib.util.module_from_spec(header_spec)
        header_spec.loader.exec_module(header_module)
        header_module.install_private_header(runtime,private_qa=True,
                                             prepare_input=candidate.math_year2_rph_document_input,single_table_ids=allowed,native_pdf=True)
        release_path=candidate_path.with_name('math_legacy_y23_release.py')
        release_spec=importlib.util.spec_from_file_location('math_y2_batch_release',release_path)
        release_module=importlib.util.module_from_spec(release_spec)
        release_spec.loader.exec_module(release_module)
        release_module.restrict_installed_hooks(runtime,original,allowed)
        mapping_rehearsed=[key for key in mapping_rehearsed if key in allowed]
        os.environ["CIKGULAJU_WEB_NATIVE_RPH_ENABLED"]="1"
        os.environ["CIKGULAJU_AUTHORITATIVE_API_TOKEN"]=AUTH
        app=Flask("private_math_legacy_audit")
        app.register_blueprint(bridge_module.create_native_sequence_rph_blueprint(runtime))
        client=app.test_client()
        headers={"Authorization":"Bearer "+AUTH}
        assert client.post(ROUTE+"/render",json={}).status_code==401
        query={"year":a.year,"subject":"MATH"}
        def get(endpoint,params):
            res=client.get(ROUTE+"/"+endpoint,query_string=params,headers=headers)
            assert res.status_code==200,(endpoint,res.status_code,res.get_json(silent=True))
            return res.get_json()
        source,units=bridge_module._source(runtime,a.year,"MATH")
        original_source,original_units=bridge_module._source(runtime,a.year,"MATH",for_rph=False)
        assert original_units==units
        catalog=bridge_module._unit_catalog(units)
        choices=[]
        for unit in catalog:
            for lesson,group in bridge_module._available_groups(source,unit,a.year,"MATH").items():
                choices.append((unit["value"],lesson,group))
        assert len(choices)==111 and len({(u,l) for u,l,_ in choices})==len(choices)
        choices=[(u,l,g) for u,l,g in choices if l in allowed]
        assert {l for _,l,_ in choices}==allowed
        (a.output/"telegram").mkdir(exist_ok=True)
        for lesson in mapping_rehearsed:
            check_telegram_selection(runtime,a.year,lesson,original_source,candidate,candidate_path.parents[1],a.output)
            unit=next(token for token,key,_ in choices if key==lesson)
            identity=get("worksheet-identity",{**query,"unit":unit,"lesson":lesson})
            original=[row for row in original_source if row.get("pdp_sequence_code")==lesson]
            assert identity["topic"]==original[0]["pdp_title"]
            assert identity["standards"]==[{"sk":row["sk_code"],"sp":row["sp_code"]} for row in original]
        for i,(unit,lesson,group) in enumerate(choices,1):
            row={"lesson_id":lesson,"unit":unit,"title":group[0].get("pdp_title"),"issues":[],"ready":False}
            selection={**query,"unit":unit,"lesson":lesson}
            # Inspect source rows separately from the actual delivery check.
            # This is an offline diagnostic on the temporary source database.
            row["source_standards"]=[{"sk":g.get("sk_code"),"sp":g.get("sp_code")} for g in group]
            row["expected_full_standards"]=candidate.full_standard_rows(Path(__file__).resolve().parents[1],a.year,[{"sk_code":g.get("sk_code"),"sp_code":g.get("sp_code")} for g in group])
            print("LEGACY_SOURCE_IDENTITY",json.dumps({"lesson_id":lesson,"title":row["title"],"standards":row["source_standards"],"textbook_refs":list(dict.fromkeys(str(g.get("textbook_ref") or "") for g in group)),"skill_metadata":list(dict.fromkeys(str(g.get("skill_metadata") or "") for g in group))},ensure_ascii=False),flush=True)
            try:
                state=bridge_module._build_state(runtime,a.year,"MATH",unit,lesson,{"class":"","date":"","time":"08:00 - 09:00","students":""})
                native=bridge_module._source_text(runtime,state)
                fields=runtime._rph_rows(state,native)
                wanted=("STANDARD KANDUNGAN","STANDARD PEMBELAJARAN","OBJEKTIF PEMBELAJARAN","KRITERIA KEJAYAAN","SET INDUKSI","AKTIVITI UTAMA","PENUTUP","PENTAKSIRAN","BAHAN BANTU MENGAJAR")
                row["source_fields"]={k:str(fields.get(k,"")) for k in wanted}
                if lesson in revisions:
                    expected_bbm=revisions[lesson]["materials"].strip().rstrip(";")
                    ref=str(state.get("textbook_ref") or "").strip()
                    if ref:
                        expected_bbm+="; Buku teks (rujukan: "+ref+")"
                    elif lesson=="MT2-PDP-007":
                        expected_bbm+="; Buku teks Jilid 1, hlm. 13–15 (rujukan topik)"
                    else:
                        row["issues"].append("REVISED_BBM_SOURCE_REFERENCE_MISSING")
                    row["expected_bbm"]=expected_bbm
                    if normalize_bbm(fields.get("BAHAN BANTU MENGAJAR"))!=normalize_bbm(expected_bbm):
                        row["issues"].append("REVISED_BBM_SOURCE_FIELD_MISMATCH")
            except Exception as exc:
                row["source_error"]=type(exc).__name__+":"+str(exc)[:150]
                print("SOURCE_DIAGNOSTIC",lesson,row["source_error"],flush=True)
            teacher={"class":f"{a.year} Amanah","date":"2027-02-01","time":"08:00 - 09:00","students":"30","reflection":"Semak hasil murid."}
            if lesson=="MT2-PDP-057":
                teacher["reflection"]="Semak hasil murid. Murid membetulkan operasi 8−3=5."
            row["expected_manual_reflection"]=teacher["reflection"]
            stem=f"Y{a.year}_{i:03d}"
            for fmt in ("word","pdf"):
                try:
                    res=client.post(ROUTE+"/render",headers=headers,json={"selection":selection,"teacher":teacher,"format":fmt})
                    if res.status_code!=200:
                        row["issues"].append(f"{fmt}:HTTP_{res.status_code}:{res.get_json(silent=True)}")
                        continue
                    data=res.data
                    if fmt=="word":
                        # Verify exact bytes survive the new scope adapter and
                        # malformed single-table structures cannot bypass it.
                        assert bridge_module.compact_sequence_word_notes(data,selection)==data
                        bad=Document(BytesIO(data))
                        bad.tables[0].cell(2,0).text="INVALID"
                        buf=BytesIO();bad.save(buf)
                        try:
                            bridge_module.compact_sequence_word_notes(buf.getvalue(),selection)
                        except ValueError:
                            pass
                        else:
                            raise AssertionError("Malformed one-table document accepted")
                    ext=".docx" if fmt=="word" else "_native.pdf"
                    (a.output/(stem+ext)).write_bytes(data)
                    text,geometry=inspect(data,fmt)
                    if not (premium_header_ok(data,fmt) if fmt=="word" else native_pdf_identity_ok(data)): row["issues"].append(fmt+"_HEADER_IDENTITY")
                    folded=" ".join(text.casefold().split())
                    if teacher["reflection"].casefold() not in folded:
                        row["issues"].append(fmt+"_MANUAL_REFLECTION_CHANGED")
                    detail=candidate.Y2_DETAILED_ACTIVITIES.get(lesson)
                    if detail and not (check_numbered_activities(text,detail) if fmt=="word" else check_native_pdf_activities(text,detail)):
                        row["issues"].append(fmt+"_DETAILED_ACTIVITY_MISSING")
                    if fmt=="pdf" and detail:
                        support=candidate.Y2_NUMBER_SUPPORT[lesson]
                        for key in ("emk","pak21","pemulihan","pengayaan"):
                            if normalize_activity(support[key]) not in normalize_activity(text):
                                row["issues"].append("pdf_REVISED_SUPPORT_MISSING:"+key)
                        with fitz.open(stream=data,filetype="pdf") as rendered:
                            bold_spans=[span["text"] for page in rendered
                                for block in page.get_text("dict")["blocks"]
                                for line in block.get("lines",[])
                                for span in line["spans"] if span["flags"]&16]
                        if any(not any(span.startswith(f"Aktiviti {i} – ") for span in bold_spans)
                               for i in range(1,4)):
                            row["issues"].append("pdf_DETAILED_ACTIVITY_HEADING_NOT_BOLD")
                    if lesson in candidate.Y2_REFLECTION_TARGETS:
                        auto_teacher={**teacher,"reflection":""}
                        auto=client.post(ROUTE+"/render",headers=headers,json={"selection":selection,"teacher":auto_teacher,"format":fmt})
                        if auto.status_code!=200:
                            row["issues"].append(fmt+"_AUTO_REFLECTION_HTTP_"+str(auto.status_code))
                        else:
                            (a.output/(stem+"_auto"+ext)).write_bytes(auto.data)
                            auto_text,auto_geometry=inspect(auto.data,fmt)
                            auto_folded=normalize_bbm(auto_text)
                            expected=normalize_bbm("____ orang murid dapat "+candidate.Y2_REFLECTION_TARGETS[lesson]+". ____ orang murid belum menguasai; "+candidate.Y2_NUMBER_SUPPORT[lesson]["pemulihan"].rstrip(".")+".")
                            if not reflection_9pt(auto.data,fmt,native_pdf=fmt=="pdf"): row["issues"].append(fmt+"_AUTO_REFLECTION_FONT_MISMATCH")
                            if expected not in auto_folded or auto_geometry is False:
                                row["issues"].append(fmt+"_AUTO_REFLECTION_MISMATCH")
                    row[fmt+"_sha256"]=hashlib.sha256(data).hexdigest()
                    if not (check_full_standards(text,row["expected_full_standards"]) if fmt=="word" else check_native_pdf_standards(text,row["expected_full_standards"])): row["issues"].append(fmt+"_FULL_DSKP_MISMATCH")
                    if lesson in revisions:
                        if not row.get("expected_bbm") or not check_revised_bbm(text,row["expected_bbm"]):
                            row["issues"].append(fmt+"_REVISED_BBM_MISMATCH")
                        objective=" ".join(revisions[lesson]["objective"].casefold().split())
                        if objective not in folded:
                            row["issues"].append(fmt+"_REVISED_OBJECTIVE_NOT_FOUND")
                    if geometry is False: row["issues"].append("NATIVE_PDF_PAGE_GEOMETRY")
                    if not reflection_9pt(data,fmt,native_pdf=fmt=="pdf"): row["issues"].append(fmt+"_REFLECTION_FONT_MISMATCH")
                    for label in ("standard kandungan","standard pembelajaran","refleksi",teacher["class"].casefold()):
                        if label not in folded: row["issues"].append(fmt+"_MISSING_"+label)
                    # Each semicolon-separated source SP must be checked independently.
                    expected_sp_codes={c.strip().casefold() for g in group for c in str(g.get("sp_code") or "").split(";") if c.strip()}
                    if lesson in mapping_rehearsed:
                        mapping=next(m for m in mass_records if m["lesson_id"]==lesson)
                        stale_codes=parse_standard_codes(mapping["original_sp"])-parse_standard_codes(mapping["proposed_sp"])
                        for stale in sorted(stale_codes):
                            if displayed_sp_has_code(text,stale):
                                row["issues"].append(fmt+"_STALE_SP_"+stale)
                    for code in sorted(expected_sp_codes):
                        if not displayed_sp_has_code(text,code):
                            row["issues"].append(fmt+"_MISSING_SP_"+code)
                except Exception as e:
                    row["issues"].append(fmt+":"+type(e).__name__+":"+str(e)[:180])
            row["stem"]=stem
            rows.append(row)
    finally:
        temp.cleanup()
    files=list(a.output.glob("*.docx"))
    if files:
        subprocess.run(["libreoffice","-env:UserInstallation=file:///tmp/lo-math-legacy-"+str(a.year),"--headless","--convert-to","pdf","--outdir",str(a.output),*[str(x) for x in files]],check=True,timeout=600)
    for row in rows:
        try:
            word_print=(a.output/(row["stem"]+".pdf")).read_bytes()
            printed,geometry=inspect(word_print,"pdf")
            if not premium_header_ok(word_print,"pdf"): row["issues"].append("WORD_PRINT_PREMIUM_HEADER_POSITION")
            if not check_full_standards(printed,row["expected_full_standards"]): row["issues"].append("WORD_PRINT_FULL_DSKP_MISMATCH")
            if row["lesson_id"] in revisions and (not row.get("expected_bbm") or not check_revised_bbm(printed,row["expected_bbm"])):
                row["issues"].append("WORD_PRINT_REVISED_BBM_MISMATCH")
            if not geometry: row["issues"].append("WORD_PRINT_PAGE_GEOMETRY")
            if normalize_bbm(row["expected_manual_reflection"]) not in normalize_bbm(printed):
                row["issues"].append("WORD_PRINT_MANUAL_REFLECTION_CHANGED")
            detail=candidate.Y2_DETAILED_ACTIVITIES.get(row["lesson_id"])
            if detail and not check_numbered_activities(printed,detail):
                row["issues"].append("WORD_PRINT_DETAILED_ACTIVITY_MISSING")
            if row["lesson_id"] in candidate.Y2_REFLECTION_TARGETS:
                auto_print,auto_geometry=inspect((a.output/(row["stem"]+"_auto.pdf")).read_bytes(),"pdf")
                expected=normalize_bbm("____ orang murid dapat "+candidate.Y2_REFLECTION_TARGETS[row["lesson_id"]]+". ____ orang murid belum menguasai; "+candidate.Y2_NUMBER_SUPPORT[row["lesson_id"]]["pemulihan"].rstrip(".")+".")
                if expected not in normalize_bbm(auto_print) or not auto_geometry:
                    row["issues"].append("WORD_PRINT_AUTO_REFLECTION_MISMATCH")
        except Exception as e: row["issues"].append("WORD_PRINT_ERROR:"+type(e).__name__)
    for row in rows:
        if row["lesson_id"] in revisions and row["lesson_id"] not in applied:
            row["issues"].append("PROPOSAL_NOT_APPLIED")
    report={"native_commit":native_pin,"combined_private_candidate":True,"mapping_rehearsed":mapping_rehearsed,"mapping_mode":"QA_READER_OVERLAY_ONLY" if mapping_rehearsed else None,"persistent_mapping_verified":False,"proposal_count":len(revisions),"applied_proposal_ids":sorted(applied),"source_commit":PIN,"status":"QA_HOLD","year":a.year,"curriculum":"KSSR SK legacy, non-DPK","count":len(rows),"technical_pass":sum(not r["issues"] for r in rows),"records":rows,"ready":False}
    (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("LEGACY SK MATH",a.year,report["technical_pass"],"/",len(rows),flush=True)
    for row in rows:
        if row["issues"]:
            print(row["lesson_id"],row["issues"],flush=True)
            fields=row.get("source_fields",{})
            print("SOURCE_REVIEW",row["lesson_id"],json.dumps({k:fields.get(k,"") for k in ("STANDARD KANDUNGAN","STANDARD PEMBELAJARAN","OBJEKTIF PEMBELAJARAN","KRITERIA KEJAYAAN")},ensure_ascii=False),flush=True)
    assert len(rows)==a.batch_size and (set(revisions)&allowed)==applied and all(not r["issues"] for r in rows),"Review defects; no production mutation"
if __name__=="__main__": main()
