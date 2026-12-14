"""KP2027 Year-1 menu: use approved private download routes, never generic KSSR generation."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "web_v1_static_preview" / "index.html").read_text(encoding="utf-8")
ALAM = (ROOT / "web" / "kp2027_alam_private_web.py").read_text(encoding="utf-8")
MATH = (ROOT / "web" / "kp2027_math_canary_web.py").read_text(encoding="utf-8")

class TestPilotNavigation(unittest.TestCase):
    def test_year1_has_only_verified_subject_routes(self):
        selector = PAGE[PAGE.index('if(choice==="kp2027"){'):PAGE.index('if(choice==="ppki"){')]
        self.assertIn('if(targetYear!=="1")return;', selector)
        self.assertIn('value:"MATH_KP2027"', selector)
        self.assertIn('value:"ALAM_KP2027"', selector)
        self.assertIn('showStep(subject,true)', selector)
        self.assertNotIn('akan datang.', selector)
        self.assertIn('RPH KP2027 • Tahun 1', selector)
        self.assertIn('PdP dipaparkan mengikut status semakan', selector)
        self.assertIn('subject.addEventListener("change",loadRphSubject)', PAGE)
        self.assertIn('ENGLISH_SK_KP2027:"/api/kp2027/sk/tahun-1/bahasa-inggeris-sk"', PAGE)
        self.assertIn('ENGLISH_SK_KP2027_V2:"/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2"', PAGE)
        self.assertIn('<meta name="cikgulaju-english-v2-enabled" content="0">', PAGE)
        self.assertIn("meta[name=\"cikgulaju-english-v2-enabled\"]", selector)
        self.assertLess(selector.index('value:"ENGLISH_SK_KP2027"'), selector.index('value:"ENGLISH_SK_KP2027_V2"'))
        self.assertLess(selector.index('value:"ENGLISH_SK_KP2027_V2"'), selector.index('value:"MORAL_KP2027"'))
        self.assertNotIn('await fetch', selector)
        preview = (ROOT / "tools" / "run_web_v1_preview.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED") == "1"', preview)
        self.assertIn('<meta name="cikgulaju-english-v2-enabled" content="1">', preview)
        self.assertIn('no-store, private', preview)
        self.assertIn('data.version!=="V2 (Text Book Based)"||data.lessons?.length!==150', PAGE)
        self.assertIn('kp2027ValidEntries(data.items,data.lessons,max)', PAGE)

    def test_subject_stays_on_same_page_with_private_lessons_and_download(self):
        start = PAGE.index('async function loadRphSubject(_event,legacyBank=false){')
        end = PAGE.index('component.addEventListener("change",async()=>{', start)
        section = PAGE[start:end]
        self.assertIn('if(curriculum.value==="kp2027")', section)
        self.assertIn('fetch(route+"/available"', section)
        self.assertIn('kp2027DisplayUnits()', section)
        self.assertIn('function kp2027DisplayPdps()', PAGE)
        self.assertIn('nombor bukan turutan RPT', PAGE)
        self.assertIn('Nombor RPH belum diselaraskan', PAGE)
        unit_dispatch = PAGE.split('unit.addEventListener("change",async()=>{', 1)[1].split('const selected=unit.value', 1)[0]
        self.assertRegex(unit_dispatch, r'if\(curriculum\.value==="kp2027"(?:\|\|[^\n]*)?\)\{kp2027DisplayPdps\(\);return;\}')
        self.assertIn('label:subject.value===pmReferenceCode?pmDisplayEntry(e):(subject.value==="ALAM_KP2027"&&kp2027PilotInventory?.catalogMode!=="rpt93"?"RPH sumber ":"PdP ")+String(e.no).padStart(3,"0")+" — "+e.tajuk+" • SP "+e.sp+(bm?" • "+(kp2027BmThematic()?e.skill:e.unit):"")', PAGE)
        self.assertIn('Pilih Unit / Kandungan', PAGE)
        self.assertIn('kp2027ValidEntries(data.items.A,data.groups.A,125)', PAGE)
        self.assertIn('kp2027ValidEntries(data.items,data.lessons,data.catalog_mode==="rpt93"?93:64)', PAGE)
        self.assertNotIn('Buka pilihan Lesson dan Download', section)
        self.assertNotIn('window.location.assign(', section)
        self.assertIn('id="kp2027-pilot-downloads" hidden', PAGE)
        self.assertIn('id="kp2027-pilot-group" hidden disabled', PAGE)
        self.assertIn('id="kp2027-pilot-word"', PAGE)
        self.assertIn('id="kp2027-pilot-pdf"', PAGE)
        self.assertIn('MATH_KP2027:"/api/kp2027/sk/tahun-1/matematik"', PAGE)
        self.assertIn('ALAM_KP2027:"/api/kp2027/sk/tahun-1/alam-dan-manusia"', PAGE)
        self.assertIn('body:JSON.stringify(payload)', PAGE)
        self.assertIn('credentials:"same-origin"', PAGE)
        self.assertIn('id="teacher-info" hidden', PAGE)
        self.assertIn('id="teacher-class"', PAGE)
        self.assertIn('id="teacher-date"', PAGE)
        self.assertIn('id="teacher-time-start"', PAGE)
        self.assertIn('id="teacher-time-end"', PAGE)
        self.assertIn('id="teacher-students"', PAGE)
        self.assertIn('id="teacher-reflection-mode"', PAGE)
        self.assertIn('id="show-materials"', PAGE)
        self.assertIn('function kp2027TeacherPayload()', PAGE)
        self.assertIn('function populateKp2027MaterialList()', PAGE)
        self.assertRegex(PAGE, r'if\(curriculum\.value==="kp2027"(?:\|\|[^\n]*)?\)populateKp2027MaterialList\(\);')
        self.assertRegex(PAGE, r'document\.getElementById\("teacher-info"\)\.hidden=!\(canSelectRph\(\)\|\|curriculum\.value==="kp2027"(?:\|\|[^\n]*)?\)\|\|!lesson\.value;')
        self.assertIn('credentials:"same-origin"', PAGE)
        self.assertIn('personalize_approved_rph', ALAM)
        self.assertIn('personalize_approved_rph', MATH)

    def test_rph_uses_common_bank_independent_of_school_group(self):
        start = PAGE.index('async function loadRphSubject(_event,legacyBank=false){')
        end = PAGE.index('component.addEventListener("change",async()=>{', start)
        section = PAGE[start:end]
        self.assertRegex(section, r'if\(inventory\.catalogMode!=="pj30-single"&&\["MATH_KP2027","BM_SK_KP2027","PJ_KP2027"\]\.includes\(code\)\)\{\s*kp2027ApplySchoolGroup\("A"\);')
        self.assertNotIn('await kp2027SavedSchoolGroup()', section)
        self.assertIn('kp2027PilotGroup.hidden=automatic;', PAGE)
        self.assertIn('kp2027PilotGroup.disabled=automatic;', PAGE)
        self.assertIn('id="rpt-kp2027-group"', PAGE)
        self.assertIn('{group,lesson:value,format,...teacherPayload}', PAGE)

    def test_pilot_downloads_still_require_private_access_and_approval(self):
        self.assertIn("CIKGULAJU_KP2027_ALAM_CANARY_ENABLED", ALAM)
        self.assertIn("CANARY_APPROVED", ALAM)
        self.assertIn("authorize_rendered_document(", ALAM)
        self.assertIn("Origin", ALAM)
        self.assertIn("CANARY_APPROVED", MATH)
        self.assertIn("authorize_rendered_document(", MATH)
        self.assertIn("Origin", MATH)
        self.assertIn("Alam dan Manusia • KP2027 Tahun 1", ALAM)

if __name__ == "__main__":
    unittest.main()
