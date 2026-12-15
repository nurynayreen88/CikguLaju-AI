import ast
from datetime import datetime
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import io
import sys

def functions(path, names, env):
    selected = [n for n in ast.parse(Path(path).read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(selected) == len(names)
    exec(compile(ast.Module(body=selected, type_ignores=[]), path, 'exec'), env)
    return env

class ProfileValidation(ValueError): pass
class ProfileConflict(ValueError): pass

KEYS=frozenset(['display_name','school_name','state_name','class_names','version'])
class ManualProfileTests(unittest.TestCase):
    def setUp(self):
        self.profile=functions('web/teacher_profile_store.py',
            {'clean_profile','save_profile','_validated_name','_version'},
            dict(PROFILE_KEYS=KEYS, AVATAR_CODES=set(), STATES={'Selangor'}, CLASS_PATTERN=re.compile(r'.+'),
            datetime=datetime, ProfileValidation=ProfileValidation, ProfileConflict=ProfileConflict,
            _profile_record=lambda *a,**k:None, _class_records=lambda r: (r or {}).get('class_profiles',[]),
            _save=lambda url,key,table,uid,values,version,**kw: values))
        self.form=dict(display_name='Cikgu Ujian', school_name='Sekolah Swasta Seri Ilmu',
            school_code='', district_name='', state_name='', class_names=['4 Jujur'], version='', manual_school=True)

    def test_manual_school_no_school_code_or_ppd_required(self):
        saved=self.profile['save_profile']('', '', 10, self.form)
        self.assertEqual(saved['school_name'],'SEKOLAH SWASTA SERI ILMU')
        self.assertIsNone(saved['school_code'])
        self.assertIsNone(saved['district_name'])
        self.assertNotIn('manual_school',saved)

    def test_reject_mix_of_manual_and_directory(self):
        for patch in [{'school_code':'ABC1234','district_name':'Petaling','state_name':'Selangor'},
                      {'district_name':'Petaling'},{'manual_school':'true'},{'school_name':' '},
                      {'school_name':'<contoh>'}]:
            with self.subTest(patch=patch), self.assertRaises(ProfileValidation):
                self.profile['save_profile']('', '', 10, {**self.form,**patch})

    def test_existing_schedule_and_version_survive(self):
        version='2026-12-11T12:00:00Z'
        self.profile['_profile_record']=lambda *args,**kw:dict(updated_at=version,
            school_code='ABC1234',class_profiles=[dict(name='4 Jujur',students=27,timetable=[dict(day='Isnin')])])
        saved=self.profile['save_profile']('', '', 10,{**self.form,'version':version})
        self.assertEqual(saved['class_profiles'][0]['students'],27)
        self.assertEqual(saved['class_profiles'][0]['timetable'],[dict(day='Isnin')])
        with self.assertRaises(ProfileConflict):
            self.profile['save_profile']('', '', 10,self.form)

    def test_unmarked_manual_name_is_not_implicitly_allowed(self):
        form=dict(self.form); form.pop('manual_school')
        with self.assertRaises(ProfileValidation):
            self.profile['save_profile']('', '', 10, form)

class ManualLogoTests(unittest.TestCase):
    def setUp(self):
        self.seen=[]
        def logo(url,key,uid,school_code='',opener=None):
            self.seen.append((uid,school_code));return b'image' if school_code=='_manual' else None
        self.api=functions('web/school_logo_store.py',{'_object_url','profile_logo_png'},
            dict(urlsplit=urlsplit,re=re, ProfileUnavailable=RuntimeError,
            BUCKET='fixture-private', MANUAL_LOGO_SCOPE='_manual',logo_png=logo))

    def test_manual_logo_private_per_teacher(self):
        path=self.api['_object_url']('https://example.invalid',7,authenticated=True,school_code='_manual')
        self.assertIn('/object/authenticated/',path)
        self.assertTrue(path.endswith('/school-logos/7/_manual/logo.png'))
        self.assertEqual(self.api['profile_logo_png']('', '', 7, '', 'ABC1234'), b'image')
        self.assertEqual(self.seen,[(7,'_manual')])

    def test_directory_and_manual_logos_are_separate(self):
        self.assertIsNone(self.api['profile_logo_png']('', '', 9, 'XYZ5678', 'ABC1234'))
        self.assertEqual(self.seen,[(9,'XYZ5678')])

class LogoUploadTests(unittest.TestCase):
    def test_manual_logo_requires_current_saved_profile(self):
        stub_logo=ModuleType("web.school_logo_store")
        stub_logo.MANUAL_LOGO_SCOPE="_manual"
        stub_logo.MAX_INPUT=1024
        writes=[]
        stub_logo.save_logo_png=lambda url,key,uid,raw,**kw: writes.append((uid,raw,kw)) or len(raw)
        stub_candidate=ModuleType("web.school_logo_candidate")
        stub_candidate.CODE=re.compile(r"[A-Z0-9]{6,12}\Z")
        bp=SimpleNamespace(post=lambda *args:lambda f:f)
        class Map(dict):
            def getlist(self,key):
                return [self[key]] if key in self else []
        request=SimpleNamespace(args={},headers={"Origin":"https://example.invalid"},host="example.invalid",
            content_length=100,mimetype="multipart/form-data",files=Map(),form=Map())
        conf={"supabase_url":"https://db.invalid","supabase_key":"fixture"}
        profile={"school_name":"SEKOLAH SWASTA", "school_code":"", "version":"2026-12-11T00:00:00Z"}
        env=functions("web/teacher_profile_routes.py",{"teacher_school_logo_put"},
            dict(bp=bp,request=request,_auth=lambda:(conf,17,None),jsonify=lambda *a,**k:a[0] if a else k,
              get_profile=lambda *a:profile,ProfileValidation=ProfileValidation,ProfileUnavailable=RuntimeError))
        def submit(**form):
            request.form=Map(form)
            request.files=Map(logo=SimpleNamespace(stream=io.BytesIO(b"fixture")))
            with patch.dict(sys.modules,{"web.school_logo_store":stub_logo,"web.school_logo_candidate":stub_candidate}):
                return env["teacher_school_logo_put"]()
        self.assertEqual(submit(school_code="",manual_profile_version="stale")[1],409)
        self.assertEqual(submit(school_code="",manual_profile_version=profile["version"],automatic="1")[1],400)
        self.assertEqual(writes,[])
        self.assertTrue(submit(school_code="",manual_profile_version=profile["version"])["saved"])
        self.assertEqual(writes[-1],(17,b"fixture",{"school_code":"_manual","automatic":False}))
        profile["school_code"]="ABC1234"
        self.assertEqual(submit(school_code="",manual_profile_version=profile["version"])[1],409)
        self.assertTrue(submit(school_code="ABC1234")["saved"])
        self.assertEqual(writes[-1][2]["school_code"],"ABC1234")


if __name__=='__main__':
    unittest.main()
