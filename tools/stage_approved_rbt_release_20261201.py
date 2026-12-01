"""Stage precisely the five reviewed RBT previews plus the editable Year 5 Word.
No public document artifacts or source changes. No activation in this script."""
import json,os,tempfile,subprocess,sys
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from collections import Counter
import fitz
from docx import Document
from PIL import Image
from web.rpt_kssr_unified_cover_candidate import word_image_part
from web.rpt_approved_cover_20261201 import cover_pdf,cover_word,is_approved_cover
AUD="cikgulaju-rbt-approved-release-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-approved-rbt-release-20261201"
RELEASE="approved-rbt-20261201"
REVIEWED={
"tahun_4.pdf":"a834ecd3157264f3b99fab8c9a4bbc5e6efd3615780e14701177d548691b648f",
"tahun_4.docx":"27f7a11c20583db6fed5799c0f34c55be38920af23adaedc657fc9389fc83484",
"tahun_5.pdf":"b1f9eac61b301caf2bb641d888c2a2b0269d532c38dd95cf06b7837b0d325fa6",
"tahun_6.pdf":"8b3b3c71546ba5b29737e8b7f87f560beae458cbaff2f9c186bf1fcdba448e04",
"tahun_6.docx":"89ded71e2cdca5d3c93c6d429d333aaa64ffde491f0686c227052923f31cfb05"}
def digest(b):return sha256(b).hexdigest()
def token():
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep="&" if "?" in endpoint else "?"
    with urlopen(Request(endpoint+sep+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:return json.load(r)["value"]
def request(name,blob=None):
    headers={"Authorization":"Bearer "+token(),"X-RPT-Object":name}
    if blob is not None:headers.update({"X-RPT-SHA256":digest(blob),"Content-Type":"application/octet-stream"})
    with urlopen(Request(URL,headers=headers,method="GET" if blob is None else "POST",data=blob),timeout=60) as r:
        result=r.read(10_000_001)
        assert len(result)<=10_000_000
        return result
def signatures(pdf):
    with fitz.open(stream=pdf,filetype="pdf") as d:
        return [(p.get_text(),digest(p.get_pixmap().samples),[(l.get("uri"),tuple(l["from"])) for l in p.get_links()]) for p in list(d)[1:]]
def qa(word,pdf):
    doc=Document(BytesIO(word));part=word_image_part(doc);d=digest(part.blob)
    tables=[t._tbl.xml for t in doc.tables]
    before=signatures(pdf)
    with fitz.open(stream=pdf,filetype="pdf") as f:assert is_approved_cover(f[0])
    img=BytesIO();Image.new("RGB",(80,80),"#224466").save(img,format="PNG")
    for identity in ({},{"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH","logo":img.getvalue()},{"school":"SEKOLAH KEBANGSAAN CONTOH "*4,"teacher":"NUR AINI BINTI ABDULLAH "*3},{"school":"École 中文","teacher":"نور عيني"},{"teacher":"GURU CONTOH"},{"logo":img.getvalue()},{"state":"Selangor"}):
        out=cover_pdf(pdf,identity);w=cover_word(word,pdf,identity,d)
        assert signatures(out)==before
        assert [t._tbl.xml for t in Document(BytesIO(w)).tables]==tables
        with fitz.open(stream=out,filetype="pdf") as f:
            txt=" ".join(f[0].get_text().split())
            assert "Kumpulan" not in txt and "NAMA GURU" not in txt
            for field in ("school","teacher"):
                val=identity.get(field)
                if val and val.isascii():assert " ".join(val.split()) in txt,(field,txt)
            if identity.get("logo"):assert f[0].get_images()
    return d
def main():
    manifest=json.loads(Path("rpt_2027/web_2027_pdfs/manifest.json").read_text())
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)
        subprocess.run([sys.executable,"-m","tools.qa_rbt_approved_cover_pagination_20261201","--year","5","--word-only","--out",str(out)],check=True)
        blobs={name:request(name) for name in REVIEWED}
        assert all(digest(blobs[name])==sha for name,sha in REVIEWED.items())
        blobs["tahun_5.docx"]=(out/"tahun_5.docx").read_bytes()
        rows={}
        for year in (4,5,6):
            word,pdf=blobs[f"tahun_{year}.docx"],blobs[f"tahun_{year}.pdf"]
            cover_sha=qa(word,pdf)
            e={"source_sha256":manifest["files"][f"rbt:{year}"]["sha256"],"cover_image_sha256":cover_sha,"academic_status":"DRAF","cover_design":"centered-rbt-20261201"}
            for fmt in ("pdf","docx"):
                name=f"tahun_{year}.{fmt}";blob=blobs[name]
                r=json.loads(request(name,blob))
                assert r=={"verified":True,"sha256":digest(blob),"bytes":len(blob)}
                e[fmt]={"path":f"{RELEASE}/rbt/{name}","sha256":digest(blob),"bytes":len(blob)}
                print("PRIVATE_RELEASE_VERIFIED",name,digest(blob),len(blob),flush=True)
            rows[f"rbt:{year}"]=e
        m={"status":"RELEASE_VERIFIED","year":2027,"groups":["A","B"],"release_id":RELEASE,"subject":"rbt","files":rows}
        print("RBT_RELEASE_MANIFEST="+json.dumps(m,sort_keys=True,separators=(",",":")),flush=True)
if __name__=="__main__":main()
