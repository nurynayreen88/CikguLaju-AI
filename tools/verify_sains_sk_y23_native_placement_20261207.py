"""Read only curriculum-owned columns from the exact deployed source checkout."""
from pathlib import Path
import json
import re
import sqlite3
import subprocess
import sys

p=Path(sys.argv[1]).resolve()
expected=sys.argv[2]
assert subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()==expected
base=p/'CikguLaju_Curriculum_Master_v25_68_SCIENCE_MATH_UPLOAD_READY.db'
replacement=p/'CikguLaju_Curriculum_Master_v25_70_SCIENCE_SEQUENCE_REPAIRED.db'
if replacement.is_file():
 source=replacement
elif base.is_file():
 source=base
else:
 source=Path('/tmp/science-production-source-copy.db')
 with source.open('wb') as out:
  for suffix in ('00','01','02'):
   with Path(str(base)+'.part'+suffix).open('rb') as f:
    while chunk:=f.read(1048576):
     out.write(chunk)
def norm(s):return ' '.join(str(s or '').split())
target={2:{'3.1.4','3.1.5','3.1.6'},3:{'3.2.5','3.3.3','3.3.4'}}
rx=re.compile(r'^SCI-Y[23]-PDP-\d+$')
with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as db:
 assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
 db.row_factory=sqlite3.Row
 cols={r[1] for r in db.execute('PRAGMA table_info(verified_pdp_sequence)')}
 required={'year_label','subject','pdp_sequence_code','verification_status','pdp_title','sk_code','sp_code','unit_title'}
 assert required<=cols,sorted(required-cols)
 for year in (2,3):
  rows=db.execute("""SELECT pdp_sequence_code,pdp_title,sk_code,sp_code,unit_title
                     FROM verified_pdp_sequence
                     WHERE year_label=? AND subject=? AND pdp_sequence_code<>'' 
                     AND COALESCE(verification_status,'') NOT IN ('REJECT_NON_SK','SOURCE_NONCORE','REJECTED')
                     ORDER BY COALESCE(source_sequence_no,9999),id""",(f'Tahun {year}','Sains')).fetchall()
  assert rows
  active={norm(r['sp_code']) for r in rows}
  rel=[{k:norm(r[k])[:180] for k in ('pdp_sequence_code','unit_title','pdp_title','sk_code','sp_code')} for r in rows
       if norm(r['sp_code']).startswith('3.') and rx.fullmatch(norm(r['pdp_sequence_code']))]
  print('SAINS_PLACEMENT '+json.dumps(dict(year=year,identity_count=len({r['pdp_sequence_code'] for r in rows}),target_present=sorted(target[year]&active),target_missing=sorted(target[year]-active),manusia=rel),ensure_ascii=False,separators=(',',':')))
