"""Prove ordinary-only placement against source identities. No Web routes, DB writes, or quota calls."""
from pathlib import Path
import copy
import json
import unittest
ROOT=Path(__file__).resolve().parents[1]
m=json.loads((ROOT/'staging/sains/ordinary_science_y23_placement_20261207.json').read_text())
KEYS=('pdp_sequence_code','unit_title','pdp_title','sk_code','sp_code')

def rehearse(year, rows, variant='ordinary'):
    original=copy.deepcopy(rows)
    if variant!='ordinary' or year not in (2,3):
        return original
    expected=next(s for s in m['catalogue_snapshot'] if s['year']==year)
    anchors={r['pdp_sequence_code']:r for r in expected['manusia']}
    candidate_rows=[r for r in m['new_candidates'] if r['year']==year]
    repairs={r['existing_id']:r for r in m['existing_repairs'] if r['year']==year}
    observed={}
    for row in rows:
        id=row.get('pdp_sequence_code')
        if id in anchors:
            if id in observed or any(row.get(k)!=anchors[id][k] for k in KEYS):
                return original
            observed[id]=row
    if set(observed)!=set(anchors):
        return original
    present={r.get('sp_code') for r in rows}
    if present.intersection(set(expected['target_missing'])):
        return original
    if set(r.get('pdp_sequence_code') for r in rows).intersection(x['staging_id'] for x in candidate_rows):
        return original
    out=[]
    for row in original:
        ident=row['pdp_sequence_code']
        fix=repairs.get(ident)
        if fix:
            row['pdp_title']=fix['title']
            row['review_marker']='ordinary-format-review-only'
        out.append(row)
        for c in candidate_rows:
            if c['after']==ident:
                out.append(dict(pdp_sequence_code=c['staging_id'],unit_title=row['unit_title'],
                    pdp_title=c['title'],sp_codes=c['sp'],ready=False,review_marker='not-a-live-id'))
    return out

class TestPlacement(unittest.TestCase):
    def test_correct_scope_and_preserved_original(self):
        self.assertEqual(m['status'],'STAGING_ONLY')
        self.assertEqual(m['variant'],'ordinary')
        self.assertEqual(len(m['existing_repairs']),2)
        self.assertEqual(len(m['new_candidates']),5)
        for src in m['catalogue_snapshot']:
            y,old=src['year'],src['manusia']
            count=len(old)
            before=copy.deepcopy(old)
            new=rehearse(y,old)
            self.assertEqual(len(new),count+(2 if y==2 else 3))
            self.assertEqual(old,before)
            self.assertEqual({c for r in new for c in r.get('sp_codes',[])},set(src['target_missing']))
            fixes=[r for r in new if r.get('review_marker')=='ordinary-format-review-only']
            self.assertEqual(len(fixes),1)
            orig=next(r for r in old if r['pdp_sequence_code']==fixes[0]['pdp_sequence_code'])
            self.assertEqual(orig['sp_code'],fixes[0]['sp_code'])
            self.assertNotEqual(orig['pdp_title'],fixes[0]['pdp_title'])
            self.assertEqual([r['pdp_sequence_code'] for r in new if not r.get('sp_codes')],[r['pdp_sequence_code'] for r in old])
    def test_fail_closed(self):
        for src in m['catalogue_snapshot']:
            y,old=src['year'],src['manusia']
            self.assertEqual(rehearse(y,old,'5p'),old)
            self.assertEqual(rehearse(5,old),old)
            drift=copy.deepcopy(old)
            drift[-1]['pdp_title']='Changed'
            self.assertEqual(rehearse(y,drift),drift)
            collision=[*old,dict(pdp_sequence_code='new-native',sp_code=src['target_missing'][0])]
            self.assertEqual(rehearse(y,collision),collision)
if __name__=='__main__': unittest.main()
