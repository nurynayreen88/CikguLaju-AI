"""Exercise Word-first profile customization and direct PDF output on isolated QA data."""
from io import BytesIO
from pathlib import Path
from hashlib import sha256
import tempfile
import fitz
from PIL import Image
from docx import Document
from tools.qa_final20_geometry_20261201 import run,exact_signature,print_geometry
from tools.kssr_rpt_compact_measured_20261201 import snapshot
from web.rpt_word_master_candidate_20261201 import personalize_word,convert_word_to_pdf
from web.rpt_kssr_unified_cover_candidate import word_image_part
import json
def sig(pdf):
    with fitz.open(stream=pdf,filetype="pdf") as d:
        return [(p.get_text(),sha256(p.get_pixmap().samples).hexdigest(),[(l.get("uri"),str(l.get("from"))) for l in p.get_links()]) for p in list(d)[1:]]
def main():
    rows=json.loads(Path("rpt_2027/selective_next20_audit_20261201.json").read_text())["records"]
    logo=BytesIO();Image.new("RGB",(80,80),"#446688").save(logo,format="PNG")
    profiles=[{},{"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH","logo":logo.getvalue()},{"school":"Sekolah Kebangsaan Contoh "*5,"teacher":"Nor Aini binti Abdullah "*4},{"school":"École 中文","teacher":"Nur Aini – نور عيني"},{"teacher":"GURU CONTOH"},{"logo":logo.getvalue()}]
    with tempfile.TemporaryDirectory() as tmp:
        for row in rows:
            if (row["subject"],row["year"]) not in (("pendidikan_moral",3),("pjpk",4),("matematik",2)):continue
            root=Path(tmp)/row["subject"];root.mkdir()
            word,_,_,_=run(row,root)
            cover=sha256(word_image_part(Document(BytesIO(word))).blob).hexdigest()
            baseline=convert_word_to_pdf(word,row["candidate_word_pages"])
            before=snapshot(Document(BytesIO(word)));base_sig=sig(baseline)
            for i,profile in enumerate(profiles):
                updated=personalize_word(word,profile,cover)
                assert snapshot(Document(BytesIO(updated)))==before
                pdf=convert_word_to_pdf(updated,row["candidate_word_pages"])
                assert sig(pdf)==base_sig,"Teaching page pixels changed"
                assert exact_signature(pdf)==exact_signature(baseline)
                print_geometry(pdf)
                if not profile:assert updated==word
                else:
                    assert word_image_part(Document(BytesIO(updated))).blob!=word_image_part(Document(BytesIO(word))).blob
                print("WORD_MASTER_PROFILE_QA="+json.dumps({"subject":row["subject"],"year":row["year"],"profile_case":i,"pages":row["candidate_word_pages"],"body_pixel_identical":True}),flush=True)
if __name__=="__main__":main()
