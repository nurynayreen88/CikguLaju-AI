"""Audit the exact deployed native ordinary-RPH renderer; no runtime changes."""
import argparse, hashlib, json, re, subprocess, unicodedata
from pathlib import Path
from io import BytesIO
from collections import Counter
import fitz
from docx import Document
from staging.matematik.documents_2027 import lessons_for_year, render_download

PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"
def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s).split()).casefold()
def page_check(path):
    with fitz.open(path) as pdf:
        return len(pdf), all(abs(p.rect.width-595.28)<2 and abs(p.rect.height-841.89)<2 for p in pdf), norm(" ".join(p.get_text() for p in pdf))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--year",type=int,choices=range(2,7),required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==PIN
    a.output.mkdir(parents=True,exist_ok=True)
    plans=sorted(lessons_for_year(a.year,dpk=a.year in (2,3)),key=lambda x:x.number)
    assert [x.number for x in plans]==list(range(1,118))
    assert Counter(x.minutes for x in plans)=={30:42,60:75}
    rows=[]
    for plan in plans:
        row={"lesson_id":plan.code,"year":a.year,"edition":"DPK3" if plan.dpk else "SK","minutes":plan.minutes,"title":plan.title,"issues":[],"ready":False}
        try:
            teacher={"class":f"{a.year} Amanah","date":"2027-02-01","time":"08:00 - 08:30" if plan.minutes==30 else "08:00 - 09:00","students":"30","reflection":"Semak hasil murid."}
            word=render_download(plan,"word",teacher)
            pdf=render_download(plan,"pdf",teacher)
            wp=a.output/(plan.code+".docx")
            pp=a.output/(plan.code+"_native.pdf")
            wp.write_bytes(word)
            pp.write_bytes(pdf)
            doc=Document(BytesIO(word))
            wt=norm(" ".join([*(p.text for p in doc.paragraphs),*(c.text for t in doc.tables for r in t.rows for c in r.cells)]))
            n,geometry,pt=page_check(pp)
            row.update(word_sha256=hashlib.sha256(word).hexdigest(),pdf_sha256=hashlib.sha256(pdf).hexdigest(),native_pages=n,word_tables=len(doc.tables))
            if n!=1 or not geometry: row["issues"].append("NATIVE_PDF_PAGE_GEOMETRY")
            for fmt,t in (("WORD",wt),("PDF",pt)):
                for label in ("Standard Kandungan","Standard Pembelajaran","Refleksi",teacher["class"],teacher["reflection"]):
                    if norm(label) not in t: row["issues"].append(fmt+"_MISSING_"+label)
                for code in plan.standards:
                    if not re.search(r"(?<![\d.])"+re.escape(code)+r"(?![\d.])",t): row["issues"].append(fmt+"_MISSING_SP_"+code)
                if re.search(r"menunjukkan\s+pengetahuan\s+atau\s+kemahiran\s+berdasarkan|mencapai\s+(?:kemahiran|objektif)\s+berdasarkan\s+standard",t): row["issues"].append(fmt+"_GENERIC_OBJECTIVE")
        except Exception as e:
            row["issues"].append("RENDER_ERROR:"+type(e).__name__+":"+str(e)[:200])
        rows.append(row)
    files=list(a.output.glob("*.docx"))
    if files:
        subprocess.run(["libreoffice","-env:UserInstallation=file:///tmp/lo-math-ordinary-"+str(a.year),"--headless","--convert-to","pdf","--outdir",str(a.output),*[str(x) for x in files]],check=True,timeout=480)
    for row in rows:
        try:
            n,g,_=page_check(a.output/(row["lesson_id"]+".pdf"))
            row["word_print_pages"]=n
            if n!=1 or not g: row["issues"].append("WORD_PRINT_PAGE_GEOMETRY")
        except Exception as e:
            row["issues"].append("WORD_PRINT_ERROR:"+type(e).__name__)
        row["status"]="PASS_TECHNICAL_ONLY" if not row["issues"] else "REVIEW_REQUIRED"
    report={"status":"QA_HOLD","source_commit":PIN,"year":a.year,"count":len(rows),"technical_pass":sum(not x["issues"] for x in rows),"records":rows,"ready":False}
    (a.output/"ordinary_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Ordinary RPH audit",a.year,report["technical_pass"],"/",len(rows))
    for row in rows:
        if row["issues"]: print(row["lesson_id"],row["issues"])
    assert report["technical_pass"]==117,"Review reported defects; do not publish"
if __name__=="__main__": main()
