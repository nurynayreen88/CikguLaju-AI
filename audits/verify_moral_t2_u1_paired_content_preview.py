from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from moral_t2_u1_paired_content_preview import FLAG, plan_for_qa
from web.moral_rpt_rph_source import load_plan
import re
root=Path(__file__).resolve().parents[1]
def sel(y,n,**kw):return dict(year=y,lesson=n,subject='MORAL',source='existing-standalone-rph',source_variant='moral-rpt-2027',selection=f'm96-{y}-{n:03}',**kw)
for year in range(2,7):
    for n in range(1,97):
        plan=load_plan(year,n)
        before=deepcopy(plan)
        with patch.dict('os.environ',{FLAG:'0'}):
            assert plan_for_qa(plan,sel(year,n),root) is plan
        with patch.dict('os.environ',{FLAG:'1'}):
            result=plan_for_qa(plan,sel(year,n),root)
            if (year,n) in {(2,4),(2,6)}:
                assert result is not plan
                changed={k for k in plan['fields'] if plan['fields'][k]!=result['fields'][k]}
                assert changed=={'OBJEKTIF PEMBELAJARAN','KRITERIA KEJAYAAN','PENTAKSIRAN','BAHAN BANTU MENGAJAR','AKTIVITI UTAMA'}
                assert re.findall(r'(?m)^[12]\. ',result['fields']['AKTIVITI UTAMA'])==['1. ','2. ']*3
                for teacher in ({'reflection':'manual text'},{'reflection_mode':'manual'}):
                    assert plan_for_qa(plan,sel(year,n,teacher=teacher),root)['qa_automatic_reflection'] is None
                assert plan_for_qa(plan,{**sel(year,n),'source':'zip'},root) is plan
                assert plan_for_qa(plan,sel(year,n),Path('/tmp/missing-moral-review-source')) is plan
            else:
                assert result is plan
        assert plan==before
print('960 flag-off/on comparisons; only 004 and 006 change when enabled. Four manual + four mismatch assertions.')
