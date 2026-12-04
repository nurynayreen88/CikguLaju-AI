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
        self.assertIn('fetch(kp2027PilotRoutes.ENGLISH_SK_KP2027_V2+"/available"', selector)
        self.assertIn('credentials:"same-origin"', selector)
        self.assertIn('d.version==="V2 (Text Book Based)"&&d.lessons?.length===150', selector)
        self.assertIn('kp2027ValidList(d.lessons,150)&&kp2027ValidEntries(d.items,d.lessons,150)', selector)
        self.assertLess(selector.index('if(v2.ok)'), selector.index('new Option("Bahasa Inggeris SK — V2 (Text Book Based)"'))
        self.assertLess(selector.index('d.version==="V2 (Text Book Based)"'), selector.index('new Option("Bahasa Inggeris SK — V2 (Text Book Based)"'))
        self.assertIn('revision===subjectLoadRevision&&curriculum.value==="kp2027"&&year.value==="1"', selector)

    def test_async_v2_option_refreshes_searchable_picker(self):
        start = PAGE.index('const option=new Option("Bahasa Inggeris SK — V2 (Text Book Based)"')
        section = PAGE[start:PAGE.index('}catch(_error)', start)]
        self.assertIn('rphSubjectPicker.update([...subject.options].slice(1).map(option=>({label:option.text,value:option.value})),{preserveOpen:true})', section)
        self.assertNotIn('rphSubjectPicker.sync()', section)
        start = PAGE.index('update(rows,{preserveOpen=false}={})')
        picker = PAGE[start:PAGE.index('const rptCurriculum=', start)]
        self.assertIn('items=rows;', picker)
        self.assertIn('if(preserveOpen&&!menu.hidden&&!control.disabled&&items.length)', picker)
        self.assertIn('filter();', picker)
        self.assertIn('else sync();', picker)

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
        self.assertIn('if(curriculum.value==="kp2027"){kp2027DisplayPdps();return;}', PAGE)
        self.assertIn('label:(subject.value==="ALAM_KP2027"&&kp2027PilotInventory?.catalogMode!=="rpt93"?"RPH sumber ":"PdP ")+String(e.no).padStart(3,"0")+" — "+e.tajuk+" • SP "+e.sp+(bm?" • "+(kp2027BmThematic()?e.skill:e.unit):"")', PAGE)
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
        self.assertIn('if(curriculum.value==="kp2027")populateKp2027MaterialList();', PAGE)
        self.assertIn('document.getElementById("teacher-info").hidden=!(canSelectRph()||curriculum.value==="kp2027")', PAGE)
        self.assertIn('credentials:"same-origin"', PAGE)
        self.assertIn('personalize_approved_rph', ALAM)
        self.assertIn('personalize_approved_rph', MATH)

    def test_rph_uses_common_bank_independent_of_school_group(self):
        start = PAGE.index('async function loadRphSubject(_event,legacyBank=false){')
        end = PAGE.index('component.addEventListener("change",async()=>{', start)
        section = PAGE[start:end]
        self.assertIn('if(["MATH_KP2027","BM_SK_KP2027","PJ_KP2027"].includes(code))', section)
        self.assertIn('kp2027ApplySchoolGroup("A");', section)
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
