"""Offline adapter for exact Moral SK Year 2 worksheet-pair QA; no production call site."""
from functools import lru_cache
from hashlib import sha1
from pathlib import Path
import json, os, re

FLAG = 'CIKGULAJU_MORAL_T2_U1_PAIRED_CONTENT_PILOT'
EXPECTED = {4: ('2f8ad2f7374c701100ede49e320c437f0d7e448a', ('1.1','1.2')),
            6: ('6e743293f6ed0377f8eb3e023e75ff183c1c23b7', ('1.4',))}
FIELDS={'OBJEKTIF PEMBELAJARAN','KRITERIA KEJAYAAN','PENTAKSIRAN','BAHAN BANTU MENGAJAR'}

@lru_cache(maxsize=1)
def pack():
    obj=json.loads(Path(__file__).with_name('moral_t2_u1_pdp004_006_candidate_fields_20261215.json').read_text(encoding='utf8'))
    assert obj['status']=='REVIEW_ONLY_NOT_LOADED'
    assert set(obj['rows'])=={'004','006'}
    for n,(blob,sp) in EXPECTED.items():
        row=obj['rows'][f'{n:03}']
        assert row['blob']==blob and tuple(row['sp'])==sp
        assert row['selection']==f'm96-2-{n:03}'
        assert row['path']==f'rph_standalone/pendidikan_moral/pengukuhan/year2/sesi_{n:03}.md'
        assert re.fullmatch('[a-f0-9]{64}',row['worksheet_sha256'])
        assert len(row['activities'])==3 and all(len(a)==3 and all(a) for a in row['activities'])
        assert set(row['replacement_fields'])==FIELDS and all(row['replacement_fields'].values())
        assert row['manual_reflection']=='PRESERVE_VERBATIM' and len(row['automatic_reflection'])==3
        assert row['minutes']==[5,20,20,10,5]
    return obj['rows']

def plan_for_qa(plan, selection, root):
    n=selection.get('lesson')
    if (os.getenv(FLAG)!='1' or type(n) is not int or n not in EXPECTED or
        selection.get('year')!=2 or selection.get('subject')!='MORAL' or
        selection.get('source')!='existing-standalone-rph' or
        selection.get('source_variant')!='moral-rpt-2027' or
        selection.get('selection')!=f'm96-2-{n:03}' or not plan):
        return plan
    row=pack()[f'{n:03}']
    if (plan.get('number'),plan.get('year'),plan.get('unit_no'),plan.get('path'))!=(n,2,1,row['path']):
        return plan
    fields=plan.get('fields',{})
    if not (FIELDS | {'AKTIVITI UTAMA','STANDARD PEMBELAJARAN'}) <= fields.keys():
        return plan
    if re.findall(r'(?<![\d.])\d+\.\d+(?![\d.])',fields['STANDARD PEMBELAJARAN'])!=row['sp']:
        return plan
    try:
        source=Path(root)/row['path']
        if source.is_symlink():return plan
        raw=source.read_bytes()
    except OSError:
        return plan
    if sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()!=row['blob']:
        return plan
    acts='\n'.join(f'Aktiviti {i}: {a}\n1. {b}\n2. {c}' for i,(a,b,c) in enumerate(row['activities'],1))
    teacher=selection.get('teacher') or {}
    reflection=None if teacher.get('reflection') or teacher.get('reflection_mode')=='manual' else tuple(row['automatic_reflection'])
    return {**plan,'fields':{**fields,**row['replacement_fields'],'AKTIVITI UTAMA':acts},
            'qa_automatic_reflection':reflection}
