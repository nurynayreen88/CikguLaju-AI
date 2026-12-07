"""Export all reviewed plans and check actual Word-to-PDF pagination."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import fitz

from web import psv_ordinary_release_20261207 as psv

def verify(root=psv.ROOT):
    with tempfile.TemporaryDirectory(prefix="psv-web-print-") as tmp:
        base=Path(tmp)
        docs, pdfs=base/"word",base/"pdf"
        docs.mkdir(); pdfs.mkdir()
        teacher={"class":"4 Cemerlang Gemilang", "date":"2027-01-18",
                 "time":"10:00 - 11:00", "students":"32",
                 "reflection":"Murid menerangkan cara menggunakan alat dan bahan. Murid yang belum menguasai menerima bimbingan berperingkat."}
        files = {}
        for y in range(2,7):
            for n in range(1,43):
                r=psv.plan(y,n,root)
                if y not in psv.YEARS:
                    assert r is None
                    continue
                assert r, (y,n)
                name=f"psv-{y}-{n:03d}"
                files[name]=r
                psv.render_word(r,docs/(name+".docx"),teacher)
        result=subprocess.run(["soffice",f"-env:UserInstallation={(base/'lo').as_uri()}",
                               "--headless","--convert-to","pdf","--outdir",str(pdfs),
                               *map(str, sorted(docs.glob("*.docx")))],
                              timeout=260, text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert result.returncode==0, result.stdout[-3000:]
        issues=[]
        for name,data in files.items():
            path=pdfs/(name+".pdf")
            if not path.is_file():
                issues.append((name,"PDF hilang"))
                continue
            with fitz.open(path) as pdf:
                if len(pdf)!=1 or not (594 < pdf[0].rect.width < 597 and 840 < pdf[0].rect.height < 843):
                    issues.append((name,"bukan satu A4",len(pdf)))
                    continue
                text=" ".join(pdf[0].get_text().split())
                if not all(key in text for key in ("Maklumat Kelas","Cemerlang","18/01/2027","Refleksi","Murid menerangkan","Keselamatan","Aktiviti 3","Penutup","Rujukan Buku Teks")):
                    issues.append((name,"kandungan cetak hilang"))
        assert not issues, issues
        print(f"{len(files)} RPH PSV Word → PDF satu halaman A4; 84 RPH T3/T6 kekal ditahan.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=psv.ROOT)
    verify(parser.parse_args().root.resolve())
