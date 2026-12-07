"""Convert exact reviewed English Y5 Word masters and verify output and boundaries."""
from argparse import ArgumentParser
from pathlib import Path
import subprocess
import tempfile
import fitz
from web import english_y5_reviewed_web_20261207 as web

def verify(root=web.LESSON_ROOT):
    with tempfile.TemporaryDirectory(prefix="english-y5-print-") as tmp:
        base=Path(tmp)
        docs,pdfs=base/"word",base/"pdf"
        docs.mkdir(); pdfs.mkdir()
        teacher={"class":"5 Bestari","date":"2027-01-18","time":"08:00 - 09:00","students":"29"}
        data={}
        for lesson in range(1,161):
            result=web.descriptor(lesson,"English Year 5",teacher,root)
            if lesson in web.CHOICE_LESSONS:
                assert result is None,(lesson,"requires separate approval")
                from web.english_y5_teacher_choice_runtime import adapt_rows
                from web.telegram_rph_parity import build_layout
                rows=adapt_rows({"subject":"English","year":5,"lesson_no":lesson},{},
                                root=root,proposal_path=root/"teacher_choice_proposals_2027.json")
                assert rows,(lesson,"missing proposal")
                result={"year":5,"subject":"ENGLISH","unit":"Teacher choice","lesson":lesson,
                        "teacher":teacher,"source":web.SOURCE,"status":"DRAF UNTUK SEMAKAN GURU",
                        "fields":[{"label":k,"value":v} for k,v in rows.items()]}
                result["telegram_layout"]=build_layout(result,web.SUBJECTS)
            assert result,(lesson,"missing approved source")
            data[f"y5-{lesson:03d}"]=result
            (docs/f"y5-{lesson:03d}.docx").write_bytes(web.document(result,"word").getvalue())
        r=subprocess.run(["soffice",f"-env:UserInstallation={(base/'lo').as_uri()}",
                          "--headless","--convert-to","pdf","--outdir",str(pdfs),
                          *map(str,sorted(docs.glob("*.docx")))],timeout=300,text=True,
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert r.returncode==0,r.stdout[-2000:]
        issues=[]
        for name,desc in data.items():
            path=pdfs/(name+".pdf")
            if not path.is_file():
                issues.append((name,"missing PDF"));continue
            with fitz.open(path) as pdf:
                if len(pdf)!=1 or not (594<pdf[0].rect.width<597 and 840<pdf[0].rect.height<843):
                    issues.append((name,"not one A4 page",len(pdf)));continue
                t=" ".join(pdf[0].get_text().split())
                if not all(s in t for s in ("DAILY LESSON PLAN","5 Bestari","18/01/2027","Monday","Reflection","Closure","Class Information")):
                    issues.append((name,"missing printed field"))
                if desc["lesson"] in web.CHOICE_LESSONS:
                    if "Teacher-choice suggestion" not in t:
                        issues.append((name,"missing draft label"))
                    continue
                if any(s in t for s in ("CADANGAN CIKGULAJU (DRAF)","PROVISIONAL DRAFT")):
                    issues.append((name,"draft label on reviewed output"))
                d=dict((f["label"],f["value"]) for f in desc["fields"])
                for key in ("MAIN LEARNING STANDARD","COMPLEMENTARY LEARNING STANDARD"):
                    if d[key] not in t:
                        issues.append((name,key))
        assert not issues,issues
        print("160 English Year 5 Word → PDF at one A4 page; 151 approved and nine explicitly marked teacher-choice drafts.")

if __name__=="__main__":
    ap=ArgumentParser()
    ap.add_argument("--root",type=Path,default=web.LESSON_ROOT)
    verify(ap.parse_args().root.resolve())
