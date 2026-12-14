"""Create a private, offline unit index alongside an existing review pack."""
import csv
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'annual_draft'
TYPE = {'core':'Teras', 'practice':'Pengukuhan', 'transfer':'Aplikasi', 'review':'Ulang kaji'}
FIXED = {7, 8, 13, 14}
RPT = 'RPT_CADANGAN_216_BC_SJKC_T1_KP2027'

def link(base,title,classes=''):
    assert (PACK/base).is_file(), base
    return f'<a class="{classes}" href="{html.escape(base)}">{html.escape(title)}</a>'

def make():
    b=json.loads((PACK/'annual_bank.json').read_text())
    sources=json.loads((ROOT/'data/kp2027_bc_sjkc_y1_yuhangjia_source_audit_20261206.json').read_text())
    rows=b['lessons']
    assert b['status']=='DRAFT_ACADEMIC_HOLD' and len(rows)==216
    assert list(dict.fromkeys(x['unit_index'] for x in rows))==list(range(1,22))
    sp={p['code']:p for st in sources['standards'] for p in st['sp']}
    sel=[]; cards=[]
    e=html.escape
    with (PACK/'Daftar_Semakan_PdP.csv').open('w', newline='',encoding='utf-8-sig') as f:
        csvw=csv.writer(f)
        csvw.writerow(['PdP','Unit','Tajuk','Halaman BT','Jenis','SP','Kriteria kejayaan','Semakan akademik','Catatan'])
        for u in sources['units']:
            n=u['index']
            unit_rows=[r for r in rows if r['unit_index']==n]
            start,end=u['printed_start'],u['printed_end']
            title=e(u['title'])
            sel.append(f'<option value="{n}">Unit {n} · {title}</option>')
            cards.append(f'<section data-unit="{n}"><h2>Unit {n} · <span lang="zh-Hans">{title}</span></h2><p class="muted">Buku teks hlm. {start}–{end} · {len(unit_rows)} PdP</p>')
            for r in unit_rows:
                i=r['pdp']
                stem=f'CIKGULAJU_BC_SJKC_T1_PDP{i:03d}'
                a,z=r['printed_pages']
                pages=str(a) if a==z else f'{a}–{z}'
                standards=' · '.join(r['sp'])
                raw='; '.join(x+' '+sp[x]['text'] for x in r['sp'])
                criteria=e(r['success_criteria'])
                kind=TYPE[r['kind']]
                tag='<strong class="tag">Dikemas kini</strong>' if i in FIXED else ''
                cards.append(f'''<article data-kind="{r['kind']}"><div><span class="muted">PdP {i:03} · {kind} · hlm. {pages} · SP {standards}</span> {tag}
    <h3 lang="zh-Hans">{e(r['title'])}</h3>
    <details><summary>Kriteria kejayaan dan standard</summary><p lang="zh-Hans">{criteria}</p><p lang="zh-Hans">{e(raw)}</p></details></div>
    <div class="actions">{link(f'Word/{stem}.docx','Word','button')} {link(f'PDF/{stem}.pdf','PDF','button')}</div></article>''')
                csvw.writerow([i,r['unit'],r['title'],pages,kind,standards,r['success_criteria'],'Belum',''])
            cards.append('</section>')
    path=PACK/'BUKA_SEMAKAN.html'
    path.write_text('''<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Semakan Bahasa Cina SJKC Tahun 1 | CikguLaju</title>
<style>
*{box-sizing:border-box}[hidden]{display:none!important}body{font:16px system-ui,sans-serif;background:#f2f5f9;color:#182d4b;margin:0;line-height:1.5}
main{max-width:950px;margin:auto;padding:28px 18px 60px}header,section,.filters{border-radius:18px;padding:22px;background:#fff;margin:0 0 16px}
header{background:#142b51;color:white}header p{max-width:65ch}h1,h2,h3{line-height:1.2;margin:0 0 8px}h1{font-size:clamp(1.75rem,5vw,2.7rem)}h3{margin:5px 0}h2{font-size:1.25rem}
.tag{background:#ffdf93;color:#423210;padding:3px 9px;border-radius:12px;font-size:.78rem;font-weight:700;display:inline-block}.muted{color:#4e6380;font-size:.88rem}
.filters,article,.actions{display:flex;gap:12px;flex-wrap:wrap}.filters label{flex:1;min-width:185px}select{display:block;margin-top:4px;width:100%;padding:9px;border:1px solid #647896;border-radius:8px;color:#142b51;background:#fff}
article{justify-content:space-between;align-items:start;border-top:1px solid #dce4ee;padding:13px 0}article>div:first-child{flex:1;min-width:min(240px,100%)}article p{margin:6px 0}
a.button{background:#e9f0fb;color:#152f55;text-decoration:none;padding:7px 12px;border-radius:8px;font-weight:650}summary{cursor:pointer;font-size:.88rem}.actions{align-items:center}
:focus-visible{outline:3px solid #ae5a15;outline-offset:3px}
</style>
<main><header><span class="tag">DRAF AKADEMIK • BELUM DI WEB</span>
<h1>Bahasa Cina SJKC Tahun 1</h1><p>KP2027 · <span lang="zh-Hans">语航家</span> · 21 unit · 216 cadangan PdP. Pilih unit dan buka Word atau PDF secara berasingan. Agihan masa tertakluk pada semakan dan jadual sekolah.</p>
<div class="actions">''' + link(RPT+'.docx','RPT Word','button')+' '+link(RPT+'.pdf','RPT PDF','button')+' '+link('Daftar_Semakan_PdP.csv','Daftar semakan','button')+'''
</div></header>
<div class="filters"><label>Unit<select id="unit"><option value="">Semua unit</option>'''+''.join(sel)+'''
</select></label><label>Jenis PdP<select id="kind"><option value="">Semua jenis</option>'''+''.join(f'<option value="{k}">{v}</option>' for k,v in TYPE.items())+'''
</select></label></div><p id="meter" role="status">216 PdP</p>'''+''.join(cards)+'''
</main><script>
const u=document.querySelector("#unit"), k=document.querySelector("#kind"), m=document.querySelector("#meter");
function filter(){let n=0; for(const s of document.querySelectorAll("section[data-unit]")){
let shown=0; for(const a of s.querySelectorAll("article")){
a.hidden=Boolean((u.value && u.value!==s.dataset.unit)||(k.value && k.value!==a.dataset.kind)); if(!a.hidden) shown++;
} s.hidden=shown===0; n+=shown;
} m.textContent=n ? n+" PdP" : "Tiada PdP untuk pilihan ini";}
u.addEventListener("change",filter);k.addEventListener("change",filter);filter();
</script></html>
''',encoding='utf-8')
if __name__=='__main__':make()
