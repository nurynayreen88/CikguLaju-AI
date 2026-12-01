"""Verify layout candidate; no publication or production writes."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json,re
import fitz
from docx import Document
from PIL import Image
from web import kp2027_year1_rpt_combined as old
from web.kp2027_year1_rpt_personalize import personalize_docx
from web.kp2027_three_cover import personalize_pdf
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/"rpt_2027/kp2027/year1_three_subject_layout_HOLD.zip"
assert sha256(path.read_bytes()).hexdigest()=="74fa3561833adafa83e8a7f9de0fcb35ae2c9f3334762a1ec86ebb059a41d53a"
buf=BytesIO();Image.new("RGB",(120,120),"#223344").save(buf,format="PNG")
profiles=[{},{"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH","state":"JOHOR","logo":buf.getvalue()},
 {"school":"Sekolah Kebangsaan Contoh "*5,"teacher":"Nor Aini bt Abdullah "*4,"state":"Pulau Pinang"},
 {"school":"Sekolah Kebangsaan École 中文","teacher":"Nur Aini – نور عيني","state":"Johor"}]
with ZipFile(path) as z:
 m=json.loads(z.read("MANIFEST_QA.json"));assert m["status"]=="HOLD_LAYOUT_QA"
 assert m["source_bundle_sha256"]==old.BUNDLE_SHA
 assert set(m["subjects"])==set(old.SUBJECTS) and len(m["files"])==6
 assert set(z.namelist())==set(m["files"])|{"MANIFEST_QA.json"}
 for subject in old.SUBJECTS:
  a,b=old.COUNTS[subject]; assert m["subjects"][subject]["counts"]==[a,b]
  name=f"RPT_KP2027_T1_{subject}_AB_FORMAT_SEMAKAN"
  docx=z.read(name+".docx");pdf=z.read(name+".pdf")
  for ext,data in (("docx",docx),("pdf",pdf)):
   entry=m["files"][name+"."+ext]; assert len(data)==entry["bytes"] and sha256(data).hexdigest()==entry["sha256"]
  source,_,digest=old._approved()[(subject,"docx")]
  assert digest==m["subjects"][subject]["source_word_sha256"]
  def table_text(data):
   return [[tuple(c.text for c in r.cells) for r in t.rows] for t in Document(BytesIO(data)).tables]
  assert table_text(source)==table_text(docx)
  with fitz.open(stream=pdf,filetype="pdf") as d:
   pages=[p.get_text() for p in d]
   assert len(pages)==m["subjects"][subject]["pages"]
   assert sum(len(re.findall(r"\bPdP\s+\d{3}\b",p)) for p in pages)==a+b
   assert all(p.strip() and "cikgulaju" not in p.lower() for p in pages)
   for i,p in enumerate(pages[1:],2):assert re.search(r"Halaman\s+"+str(i)+r"\b"," ".join(p.split()))
   for p in pages:
    if re.search(r"\bPdP\s+\d{3}\b",p):assert "MINGGU / KUMPULAN" in " ".join(p.split())
  for profile in profiles:
   word=personalize_docx(docx,profile); output=personalize_pdf(pdf,profile)
   assert table_text(word)==table_text(docx)
   with fitz.open(stream=output,filetype="pdf") as o:
    assert [p.get_text() for p in o][1:]==pages[1:]
    assert all(x in o[0].get_text() for x in ("Disediakan oleh:","Disemak oleh:","Disahkan oleh:"))
   if not profile:assert word==docx and output==pdf
  print(subject,a+b,len(pages),"pages; cover/sequence QA passed")
