"""Staging only: compact English SJK Year 1 using the private Bright Minds archive.

No new archive, no SK changes, no user route or release flag. The same compact
activities feed RPH and RPT. School timetable determines lesson duration.
"""
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
import json
import os
from pathlib import Path
from zipfile import ZipFile

from web import kp2027_english_y1_v2_private as source
from web import kp2027_english_y1_v2_rpt as rpt_source

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "audits/kp2027_english_sjk_y1_compact_activity_overlay_20261204.json"
LABEL = "Bahasa Inggeris SJK"
PREFIX = "CIKGULAJU_KP2027_ENGLISH_SJK_YEAR1"

@lru_cache(maxsize=1)
def activities():
    data = json.loads(OVERLAY.read_text(encoding="utf-8"))
    rows = data["records"]
    if (data["status"] != "QA_HOLD" or data["ready"] is not False
            or data["label"] != LABEL or data["duration_minutes"] is not None
            or data["source_archive_sha256"] != source.DIGEST
            or tuple(r["lesson"] for r in rows) != source.EXPECTED):
        raise ValueError("Unexpected SJK overlay")
    for row in rows:
        if set(row) != {"lesson","model","guided","application","criterion"}:
            raise ValueError("Invalid compact activity fields")
        for key in ("model","guided","application","criterion"):
            if not isinstance(row[key],str) or not 0 < len(row[key]) <= 180:
                raise ValueError("Invalid compact activity length")
    if len({r["model"] for r in rows}) != 150:
        raise ValueError("Duplicate lesson model")
    return {r["lesson"]:r for r in rows}


# Each standard has its own instructional scaffolding. These steps explain how
# to perform the existing compact task, not a new exercise or a second round.
# The lesson-specific core (model, guided, application) remains unchanged.
METHODS = {
    "1.1.1": ("Recognising the Target Sounds","Sound-card Practice","Listening Check",
        "The teacher articulates each phoneme clearly without adding an unnecessary vowel; pupils listen to the contrast between the model sounds.",
        "The teacher points out any confusing sound contrast using the same cards and gives immediate corrective feedback.",
        "The teacher checks pupils' choices against the spoken sounds without showing the correct card first."),
    "1.2.1": ("Listening to Familiar Words","Matching Spoken Words","Recognition Check",
        "The teacher uses the pictured context to clarify the listening target without revealing the answers to the recording.",
        "Pupils indicate their choices as the words are played slowly and clearly; the teacher observes whether they recognise the spoken labels.",
        "The teacher records correct choices against the success criterion, avoiding written-word clues during the listening check."),
    "1.2.2": ("Demonstrating the Instructions","Following the Instructions","Action Check",
        "The teacher demonstrates the meaning of each short instruction using the relevant object, picture or gesture.",
        "The teacher delivers one instruction at a time and repeats it slowly if needed, allowing pupils to respond through actions.",
        "The teacher observes whether each pupil completes the correct action rather than simply copying a classmate."),
    "1.2.3": ("Understanding Short Prompts","Listening and Responding","Response Check",
        "The teacher points to the relevant visual and models how to respond to one short question or statement.",
        "The teacher allows thinking time, repeating the same prompt slowly when necessary rather than adding unrelated questions.",
        "The teacher records whether the pupil's choice or response shows understanding of the spoken meaning."),
    "1.3.1": ("Introducing Picture Clues","Inferring Spoken Meaning","Meaning Check",
        "The teacher directs pupils' attention to the visual clue while saying the target word, without translating it immediately.",
        "Pupils use the picture or icon to make a choice; the teacher redirects attention to the relevant clue when they are unsure.",
        "The teacher checks whether pupils link the spoken word to its meaning without being given the answer."),
    "2.1.1": ("Modelling Personal Phrases","Preparing a Short Description","Sharing Personal Information",
        "The teacher models the pronunciation and simple sentence pattern, then allows pupils to prepare their own information using a visual prompt.",
        "The teacher supports pupils with a short phrase frame and gives feedback on intelligibility while they prepare.",
        "The teacher listens for the required personal details and accepts simple words or short phrases that convey the intended meaning."),
    "2.2.1": ("Modelling Social Expressions","Practising a Short Dialogue","Using Polite Expressions",
        "Pupils listen to the model and repeat the useful expressions with appropriate tone and gestures.",
        "The teacher monitors the paired exchange, prompting pupils to respond appropriately and correcting pronunciation when needed.",
        "The teacher observes each pupil's use of the expressions in the existing exchange and records achievement against the stated criterion."),
    "2.2.2": ("Modelling Questions and Answers","Partner Question Practice","Personal Exchange Check",
        "Pupils listen to the model question and short answer, noticing how pictures or gestures support the meaning.",
        "The teacher monitors the exchange and provides a brief question or answer frame to pupils who need support.",
        "The teacher listens for meaningful questions and answers from both partners and records the completed exchanges."),
    "2.4.1": ("Modelling a Request for Help","Practising Clarification","Clarification Check",
        "Pupils observe how a simple phrase or gesture can indicate that they have not understood the speaker.",
        "The teacher supports the pair with a short model if a pupil cannot find an appropriate word or gesture.",
        "The teacher checks whether pupils independently signal misunderstanding in the planned exchange rather than guessing the instruction."),
    "3.1.1": ("Recognising Letter Shapes","Matching Letters","Letter Recognition Check",
        "The teacher draws attention to the distinctive shapes of the selected letters, including any easily confused forms.",
        "The teacher checks pupils' choices and points to the distinguishing shape when a letter is confused with another.",
        "The teacher records each pupil's correct recognition of the target letter forms; handwriting is not required for this reading check."),
    "3.1.2": ("Locating Sounds in Words","Supported Sounding Out","Sound-position Check",
        "The teacher demonstrates how the spoken sounds correspond to the beginning, middle or end of the example word.",
        "The teacher provides the counters or sound cards as prompts and models a difficult sound only when support is needed.",
        "The teacher listens to the target sounds in each word and records correct responses with the permitted support."),
    "3.1.3": ("Modelling Phoneme Blending","Guided Blending","Blending Check",
        "The teacher says the separate sounds and joins them smoothly to demonstrate how they form the whole word.",
        "Pupils use the same sound tiles to join phonemes in order; the teacher corrects any extra vowel sound or incorrect sequence.",
        "The teacher listens to pupils blend the words from the existing set and records the number blended accurately."),
    "3.1.4": ("Modelling Phoneme Segmentation","Guided Segmentation","Segmentation Check",
        "The teacher separates the word into spoken phonemes, using one counter for each sound rather than each written letter.",
        "The teacher checks the sequence of counters and gives brief corrective modelling when a pupil misses or combines a sound.",
        "The teacher records whether the counters or spoken phonemes represent the complete sound sequence of the target words."),
    "3.2.1": ("Introducing the Information Text","Locating Key Details","Information Check",
        "The teacher points out how headings, numbers or illustrations help pupils locate information in the cited text.",
        "Pupils refer to the same poster, flyer or notice; the teacher prompts them to scan the relevant section without supplying the answer.",
        "The teacher checks the selected information against the text and records whether the requested details are located accurately."),
    "3.2.2": ("Reading Illustrated Information","Matching Text and Pictures","Understanding Check",
        "The teacher reads one short example with the class and demonstrates how its illustration supports the meaning.",
        "The teacher directs pupils to the relevant words and pictures when they are unsure, keeping the response focused on the stated information.",
        "The teacher checks pupils' selections or answers against the cited text rather than relying on picture recognition alone."),
    "3.2.3": ("Introducing the Invitation","Locating Invitation Details","Invitation Check",
        "The teacher shows where the event and schedule details appear in the invitation and models locating one example.",
        "Pupils refer back to the invitation while the teacher uses simple prompts to guide attention to the relevant information.",
        "The teacher checks the event, day, time and place responses against the invitation and records achievement."),
    "3.3.1": ("Introducing Written Picture Clues","Matching Words to Meanings","Word Meaning Check",
        "The teacher demonstrates how a picture or icon gives a clue to the meaning of the written word.",
        "Pupils use the accompanying visual to infer the word's meaning; the teacher redirects them to the clue if necessary.",
        "The teacher checks pupils' choices against the printed words and pictures without giving a translation before the response."),
    "3.3.2": ("Introducing the Picture Dictionary","Finding and Grouping Words","Dictionary Check",
        "The teacher shows how to locate an entry and use its picture to confirm the meaning of the word.",
        "Pupils use the same dictionary to find the target entries; the teacher clarifies the grouping labels without selecting the entries for them.",
        "The teacher checks both the words pupils have located and the categories assigned to those words."),
    "4.1.1": ("Demonstrating Pencil Control","Guided Line Practice","Pencil-control Check",
        "The teacher demonstrates a comfortable sitting position and pencil grip, drawing one pattern slowly so pupils can observe the movement.",
        "The teacher monitors grip, posture and control while pupils complete the stated paths, offering brief guidance without adding extra patterns.",
        "The teacher observes the remaining pattern and checks control of the pencil, posture and grip against the success criterion."),
    "4.1.2": ("Demonstrating Letter Formation","Guided Handwriting","Handwriting Check",
        "The teacher demonstrates the starting point, stroke direction, shape and size of the target letters.",
        "The teacher checks the selected letter or word forms while pupils write, prompting corrections to shape, alignment or spacing where relevant.",
        "The teacher checks the completed writing for correct formation and legibility using only the stated letter and word set."),
    "4.2.1": ("Modelling Capital Letters","Correcting Names","Capital-letter Check",
        "The teacher contrasts the uppercase and lowercase first letters in the example name and explains why the capital is needed.",
        "The teacher prompts pupils to locate the first letter of each name and checks their corrections without adding unrelated punctuation work.",
        "The teacher examines the completed names and records correct use of capital letters against the criterion."),
    "4.2.2": ("Introducing Familiar Spellings","Guided Spelling Practice","Spelling Check",
        "The teacher uses the picture cues to establish the familiar word meanings and demonstrates how to attend to the correct letter sequence.",
        "The teacher supports pupils with the planned word or letter bank where provided and gives feedback on misplaced or missing letters.",
        "The teacher checks the final spellings against the target words and records the number spelled correctly."),
    "4.2.3": ("Modelling a Simple Message","Preparing Message Content","Message Writing Check",
        "The teacher highlights the basic vocabulary and one-clause sentence pattern in the model message.",
        "The teacher supports pupils in choosing relevant words from the picture or model, checking that each planned message conveys a clear meaning.",
        "The teacher checks the completed messages for meaningful basic vocabulary and structure without requiring a longer composition."),
    "4.3.3": ("Introducing the Personal Information Model","Preparing Personal Details","Personal Writing Check",
        "The teacher shows how the model conveys basic personal information using a short phrase or sentence.",
        "Pupils select the details they wish to share; the teacher provides the existing visual or phrase support as needed.",
        "The teacher checks whether the written phrases or sentences convey the required personal details, without demanding unnecessary extra writing."),
}

def explained_activities(row):
    a=activities()[row["lesson"]]
    code=row["learning_standard"]
    if code not in METHODS:
        raise ValueError("Unknown SJK instructional standard")
    m=METHODS[code]
    result=[]
    for i,key in enumerate(("model","guided","application")):
        task=a[key]
        # The source overlay uses short imperatives. Make the actor clear
        # without changing the target action, quantity, material or outcome.
        if task.startswith(("Pupils ","Pairs ","Each pupil ")):
            first=task
        else:
            first=("The teacher " if i==0 else "Pupils ")+task[0].lower()+task[1:]
            # Some check-phase imperatives specify a teacher action.
            if (i==2 and (task.startswith(("Replay ","Give ")) or row["lesson"]==12)) or (i==1 and task.startswith("Model ")):
                first="The teacher "+task[0].lower()+task[1:]
        # Imperative-to-prose conversion is explicit; preserve grammatical
        # agreement via a small verb map rather than changing task substance.
        if first.startswith("The teacher "):
            verbs={"model":"models","show":"shows","play":"plays","point":"points","demonstrate":"demonstrates","read":"reads","introduce":"introduces","use":"uses","say":"says","give":"gives","replay":"replays","ask":"asks"}
            prefix="The teacher "
            tail=first[len(prefix):]
            verb,sep,rest=tail.partition(" ")
            first=prefix+verbs.get(verb,verb)+sep+rest
        result.append((m[i],first,m[i+3]))
    return result

def replace(p,text):
    rpt_source.replace_paragraph(p,text)

def replace_cell(cell, texts, prototypes=None):
    """Copy existing paragraph styling, not the content of the SK activities."""
    from docx.text.paragraph import Paragraph
    old = list(cell.paragraphs)
    if not old or not all(p.runs for p in old):
        raise ValueError("Unexpected template paragraphs")
    prot = prototypes or [old[0]]*len(texts)
    if len(prot) != len(texts):
        raise ValueError("Paragraph prototype mismatch")
    for (value,bold),template in zip(texts,prot):
        xml = deepcopy(template._p)
        cell._tc.append(xml)
        p = Paragraph(xml,cell)
        replace(p,value)
        p.runs[0].bold = bold
    for p in old:
        p._p.getparent().remove(p._p)

def replace_labels(doc):
    """Only change known edition markers, preserving style and user identity."""
    changes = {
        "ENGLISH  •  YEAR 1":"ENGLISH SJK  •  YEAR 1",
        "KURIKULUM PERSEKOLAHAN 2027  |  V2 (Text Book Based)":"KURIKULUM PERSEKOLAHAN 2027",
        "English SK  •  Year 1  •  2027":"English SJK  •  Year 1  •  2027",
        "ANNUAL TEACHING PLAN — ENGLISH YEAR 1":"ANNUAL TEACHING PLAN — ENGLISH SJK YEAR 1",
        "ANNUAL TEACHING PLAN  •  ENGLISH YEAR 1  •  KP2027":"ANNUAL TEACHING PLAN  •  ENGLISH SJK YEAR 1  •  KP2027",
    }
    for p in doc.paragraphs:
        if p.text in changes:
            replace(p,changes[p.text])
    for sec in doc.sections:
        for part in (sec.header,sec.first_page_header,sec.even_page_header):
            for p in part.paragraphs:
                if p.text in changes:
                    replace(p,changes[p.text])

def compact_word(original,row,fields=None):
    from docx import Document
    from docx.shared import Pt
    # Personalize with the established private SK template before adaptation.
    word,_ = source.personalize(original,row,fields or {})
    d = Document(BytesIO(word))
    if tuple(len(t.rows) for t in d.tables)!=(1,9,4,2):
        raise ValueError("Unexpected RPH template")
    a = activities()[row["lesson"]]
    subject = d.tables[0].cell(0,0).paragraphs[0]
    if source.normalized(subject.text)!="Subject English":
        raise ValueError("Unexpected source subject")
    # Preserve the label and tab structure; do not create a second subject field.
    replace(subject,"Subject\tEnglish SJK")
    standard=d.tables[1]
    cs,ls=standard.cell(0,1).text,standard.cell(1,1).text
    for n,label in ((2,"Learning Objectives"),(3,"Success Criteria"),(8,"Assessment")):
        if standard.cell(n,0).text!=label:
            raise ValueError("Unexpected RPH assessment fields")
    # Preserve original curriculum objective; focus the evidence and assessment.
    replace_cell(standard.cell(3,1),[(a["criterion"],False)])
    replace_cell(standard.cell(8,1),[("Observe individual evidence: "+a["criterion"],False)])
    phase=d.tables[2]
    if [phase.cell(n,0).text for n in (1,2,3)]!=["Set Induction","Main Activities","Closure"]:
        raise ValueError("Unexpected teaching phases")
    replace_cell(phase.cell(1,1),[("1. Introduce the Student Book topic and learning target.",False)])
    main=phase.cell(2,1)
    headings=[p for p in main.paragraphs if p.text.startswith("Activity ")]
    steps=[p for p in main.paragraphs if p.text.startswith("1. ")]
    if len(headings)!=3 or len(steps)<3:
        raise ValueError("Unexpected activity styles")
    lines=[]
    explained=explained_activities(row)
    prototypes=[]
    for n,(title,first,detail) in enumerate(explained,1):
        lines.extend([(f"Activity {n}: {title}",True),("1. "+first,False),("2. "+detail,False)])
        prototypes.extend((headings[n-1],steps[n-1],steps[n-1]))
    replace_cell(main,lines,prototypes)
    replace_cell(phase.cell(3,1),[("1. Review one response and identify pupils needing support.",False)])
    # Keep the existing remedial/enrichment content and manual/auto reflection.
    ref=d.tables[-1].cell(1,1).paragraphs[0]
    if ref.runs:
        ref.runs[0].font.size=Pt(9)
    for p in d.paragraphs:
        if p.text.strip()=="V2 (Text Book Based)":
            replace(p,"English SJK")
        elif "V2 (Text Book Based)" in p.text:
            replace(p,p.text.replace("V2 (Text Book Based)","SJK"))
    d.core_properties.title=f"English SJK Year 1 — {row['title']}"
    d.core_properties.subject="KP2027 English SJK"
    if standard.cell(0,1).text!=cs or standard.cell(1,1).text!=ls:
        raise ValueError("Standards changed")
    expected=[cs,ls,standard.cell(2,1).text,standard.cell(5,1).text,
              row["title"],"English SJK",a["criterion"],
              *(v for _,first,detail in explained for v in (first,detail)),ref.text]
    for p in d.tables[0].cell(0,1).paragraphs:
        if "\t" in p.text:
            expected.append(p.text.split("\t",1)[1])
    out=BytesIO()
    d.save(out)
    return out.getvalue(),expected

def verify_rph(pdf,expected):
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        if len(doc)!=1 or abs(doc[0].rect.width-595.28)>2 or abs(doc[0].rect.height-841.89)>2:
            raise ValueError("SJK RPH page geometry")
        p=doc[0]
        text=p.get_text()
        for i,value in enumerate(expected):
            if value and not source.contains_pdf_field(text,value):
                raise ValueError(f"SJK RPH missing expected field {i}")
        for block in p.get_text("blocks"):
            if block[0]<5 or block[1]<5 or block[2]>p.rect.width-5 or block[3]>p.rect.height-5:
                raise ValueError("SJK RPH outside safe bounds")
    return pdf

def rph_word(archive,rows,number,fields=None):
    if type(number) is not int or number not in source.EXPECTED:
        raise ValueError("Unknown SJK lesson")
    row=rows[number]
    with ZipFile(BytesIO(archive)) as z:
        raw=source.verify_member(z,row,"word")
    return compact_word(raw,row,fields)

def rpt_word(archive,rows,identity=None):
    from docx import Document
    d=Document(BytesIO(rpt_source.repair_word(archive,rows,identity)))
    replace_labels(d)
    notes=[
        ("One common lesson sequence for SK.", "One common sequence of 150 lessons for SJKC and SJKT. Teaching blocks follow the shared textbook sequence; the school adapts lesson duration and grouping to its verified timetable and annual allocation. Reserve assessment time and state-specific holidays."),
        ("Term breaks (2027 V1 reference;", "Term breaks: refer to the official 2027 school calendar and relevant state holidays. No new dates are prescribed in this planning draft."),
        ("Dates and actual lesson allocation", "Confirm actual dates and allocation with the school before use. Compact core tasks are matched to all 150 Bright Minds lessons; use remedial and enrichment work as needed."),
        ("Ministry of Education Malaysia. Dokumen Kurikulum Bahasa Inggeris SK", "Ministry of Education Malaysia. Dokumen Kurikulum Bahasa Inggeris Sekolah Jenis Kebangsaan Tahun 1, Kurikulum Persekolahan 2027, ISBN 978-967-420-800-4."),
        ("CikguLaju English SK Year 1 RPT V1", "CikguLaju English SJK Year 1: shared Bright Minds sequence with compact SJK activities."),
        ("The SJK curriculum and allocation must be confirmed independently.", "All 24 active Learning Standards match the SK curriculum. Confirm final SJK time allocation and actual Activity Book/audio references before release."),
    ]
    for prefix,new in notes:
        matches=[p for p in d.paragraphs if p.text.startswith(prefix)]
        if len(matches)!=1:
            raise ValueError("Unexpected RPT note")
        replace(matches[0],new)
    seen=[]
    compact=activities()
    for t in d.tables[1:]:
        for row in t.rows[1:]:
            cells=row.cells
            n=int(cells[1].text)
            seen.append(n)
            a=compact[n]
            # Two concise lines, retaining the original cell's paragraph styling.
            ps=cells[4].paragraphs
            if len(ps)!=2:
                raise ValueError("Unexpected RPT activity layout")
            replace(ps[0],a["guided"]+" "+a["application"])
            replace(ps[1],"Evidence: "+a["criterion"])
    if tuple(seen)!=source.EXPECTED:
        raise ValueError("SJK RPT sequence changed")
    d.core_properties.title="Annual Teaching Plan — English SJK Year 1"
    d.core_properties.subject="KP2027 English SJK"
    out=BytesIO()
    d.save(out)
    return out.getvalue()

def pdf_layout_text(text):
    """Ignore discretionary hyphens and rejoin printed compounds broken at a line end."""
    import re
    text=text.replace("\u00ad","")
    text=re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)","-",text)
    return source.normalized(text)

def verify_rpt(pdf,word):
    import fitz
    import re
    rpt_source.verify_pdf(pdf,word)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        pages=[pdf_layout_text(p.get_text()) for p in d]
        text=source.normalized(" ".join(pages))
        if "ENGLISH SJK" not in text or "978-967-420-800-4" not in text:
            raise ValueError("Missing SJK edition reference")
        lesson_pages={}
        for page_index,page in enumerate(d):
            for match in re.findall(r"(?m)^\s*(\d{3})\s*$",page.get_text()):
                lesson_pages[int(match)]=page_index
        for n,a in activities().items():
            index=lesson_pages[n]
            page=pages[index]
            for key in ("guided","application","criterion"):
                expected=pdf_layout_text(a[key])
                if expected not in page:
                    # Retain strict page-level evidence. Diagnostic booleans only;
                    # no paid document text is printed or exposed in logs.
                    elsewhere=int(expected in text)
                    after=int(index+1<len(pages) and expected in pages[index+1])
                    raise ValueError(f"SJK RPT missing activity {n} {key} page={index+1} elsewhere={elsewhere} next_page={after}")
    return pdf


def check_real_documents(config, converter, numbers=(1,15,40,81,103,150)):
    """Read-only real archive validation; all Word masters and bounded PDF samples.

    Explicitly report partial PDF coverage. No route, account lookup, quota debit,
    DB writes, archive copies, user data, or production enablement.
    """
    import logging
    from hashlib import sha256
    log=logging.getLogger("gunicorn.error")
    if not isinstance(numbers,tuple) or len(set(numbers))!=len(numbers):
        raise ValueError("Invalid sample selection")
    raw,rows=source.load_private(config["supabase_url"],config["supabase_key"])
    all_words=0
    pdf_count=0
    for n in source.EXPECTED:
        try:
            word,expected=rph_word(raw,rows,n)
            all_words+=1
            if n in numbers:
                pdf=converter(word,1,timeout=28)
                verify_rph(pdf,expected)
                pdf_count+=1
                log.info("KP2027_ENGLISH_SJK_RPH_SAMPLE_PASS lesson=%03d",n)
        except Exception as exc:
            raise ValueError(f"SJK RPH QA failed lesson={n:03d} type={type(exc).__name__}: {str(exc) if type(exc) is ValueError and str(exc).startswith('SJK RPH') else 'controlled failure'}") from None
    rpt=rpt_word(raw,rows)
    pdf=converter(rpt,rpt_source.EXPECTED_PAGES,timeout=45)
    verify_rpt(pdf,rpt)
    result={"word_count":all_words,"pdf_sample_count":pdf_count,
            "rpt_pages":rpt_source.EXPECTED_PAGES,
            "rpt_word_sha":sha256(rpt).hexdigest(),"rpt_pdf_sha":sha256(pdf).hexdigest()}
    log.info("KP2027_ENGLISH_SJK_REAL_QA words=%d pdf_samples=%d rpt_pages=%d",
             all_words,pdf_count,result["rpt_pages"])
    return result


PROBE_FLAG = "CIKGULAJU_KP2027_ENGLISH_SJK_Y1_QA_PROBE"

def check_production():
    """Opt-in bounded QA only. No public SJK menu or download route."""
    import logging
    import os
    from web_v1_telegram_auth_routes import _config
    from web import rpt_word_master_remote
    log=logging.getLogger("gunicorn.error")
    if os.environ.get(PROBE_FLAG)!="1":
        return
    try:
        config=_config()
        if not config or config.get("account_backend")!="supabase":
            raise ValueError("Private config unavailable")
        rpt_word_master_remote.warmup(timeout=90)
        check_real_documents(config,rpt_word_master_remote.convert)
    except (ValueError,rpt_source.PdfQAError) as exc:
        # Only explicitly generated non-sensitive diagnostics.
        msg=str(exc)
        safe=msg if msg.startswith(("SJK RPH QA failed lesson=","SJK RPT missing activity ","page_count=","page_geometry ","block_bounds ","lesson_sequence ","title_missing ","Missing SJK edition reference")) else type(exc).__name__
        log.warning("KP2027_ENGLISH_SJK_REAL_QA_FAILED reason=%s",safe[:240])
    except Exception as exc:
        log.warning("KP2027_ENGLISH_SJK_REAL_QA_FAILED type=%s",type(exc).__name__)


FLAG = "CIKGULAJU_KP2027_ENGLISH_SJK_Y1_ENABLED"
RPT_FLAG = "CIKGULAJU_KP2027_ENGLISH_SJK_Y1_RPT_ENABLED"
CODE = "english_sjk"
FILENAME = "CIKGULAJU_RPT_KP2027_ENGLISH_SJK_YEAR1"

def render_pair(number, fields, config, converter=None):
    from web import rpt_word_master_remote
    raw,rows=source.load_private(config["supabase_url"],config["supabase_key"])
    word,expected=rph_word(raw,rows,number,fields)
    if os.getenv("CIKGULAJU_RPH_BLACK_TYPE_KP2027_BI_SJK") == "1":
        from web.rph_black_type import normalize_word_master
        word = normalize_word_master(word)
    if os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_EN_SJK_BOOK") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.25)
    from web.rph_subject_palette import recolor_rph
    word = recolor_rph(word, "ENGLISH", ("E8F0F8", "E4F0F6"))
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=28)
    return word,verify_rph(pdf,expected)

def render_rpt(config, identity=None, converter=None):
    from web import rpt_word_master_remote
    raw,rows=source.load_private(config["supabase_url"],config["supabase_key"])
    word=rpt_word(raw,rows,identity)
    pdf=(converter or rpt_word_master_remote.convert)(word,rpt_source.EXPECTED_PAGES,timeout=45)
    return word,verify_rpt(pdf,word)

