"""Chinese Year 1 core RPH draft, Word-first; explicitly not annual/approved."""
import json, os, re, shutil, subprocess, tempfile, hashlib
from pathlib import Path
from io import BytesIO
from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'CIKGULAJU_KP2027_BC_SJKC_T1'
FONT = 'Noto Sans CJK SC'
LIGHT = 'E4EAF4'
DATA = ROOT / 'data' if (ROOT/'data').exists() else ROOT
def load():
    s=json.loads((DATA/'kp2027_bc_sjkc_y1_yuhangjia_source_audit_20261206.json').read_text())
    b=json.loads((DATA/'kp2027_bc_sjkc_y1_yuhangjia_rph_candidates_20261206.json').read_text())
    assert s['academic_release']=='HOLD' and b['status']=='DRAFT_ACADEMIC_HOLD'
    sk={k['code']:k['text'] for k in s['standards']}
    sp={a['code']:a['text'] for k in s['standards'] for a in k['sp']}
    rows=b['lessons']
    assert len(rows)==87 and [r['pdp'] for r in rows]==list(range(1,88))
    assert {p for r in rows for p in r['sp']}==set(sp)
    return s, rows, sk, sp

# Skill-specific scaffolds apply to the exact textbook task, not substitute textbook content.
SUPPORT = {
'1.1.1':('教师重读情境句，提供两张图让学生听词选义。','听含相同词语的新短句，以动作或口语表现词义。','情境图、目标词图卡','专注聆听'),
'1.1.2':('教师分段重读，学生借两幅图选择关键词。','改变所学图卡顺序，听完再复述要点。','图片卡、关键词卡','信息提取'),
'1.1.3':('配表情图重听两种语气，选择相应感情。','换一种语气说同一句话，让同伴推测感情。','表情卡、句卡','同理心'),
'2.1.1':('教师提供称呼和句式卡；先跟说再配对演练。','换一个交谈对象，调整称呼和语气后再回应。','角色卡、句式卡','礼貌沟通'),
'2.1.2':('提供一个提问句和一个答句，师生先演练一轮。','添加一个与话题相关的问题，并回应同伴。','角色卡、话题图','合作交流'),
'2.2.1':('按图提示用关键词组成一句完整句，教师引导补充。','不用提示图，再说出一个有关细节。','情境图、关键词卡','口语表达'),
'2.2.2':('用三张情节图及先后提示，逐图说一句话。','以故事人物角度补说一句感受和原因。','情节图、顺序卡','条理表达'),
'3.1.1':('教师分解声韵或声调，学生先跟读易错音后拼读。','把已学声韵卡重新组合，读出新排列的音节。','拼音卡、声调卡','自主学习'),
'3.1.2':('学生先借图找字，再跟读，说明图中含义。','遮盖图片识字，选一个已学字说出相关词语。','字卡、图卡','观察联想'),
'3.2.1':('教师逐页指示图中文字线索，学生选图回应。','根据图文预测下一页并说明理由。','教师原创四页图画书、课本图','安全意识'),
'3.3.1':('回到对应图文，教师提出一项问题并提供关键词。','依据课文解释人物选择或事件发生的原因。','课本、情节图','阅读理解'),
'3.4.1':('教师分句范读并配拍手节奏，学生跟读。','独立诵读一小段，尝试用适当的节奏和重音。','课本、节奏卡','欣赏韵律'),
'3.4.2':('教师示范停顿和语气，学生逐句跟读。','换不同角色或语气朗读并说明表达效果。','句卡、课本','表达感情'),
'4.1.1':('按握笔与坐姿图示逐项调整，教师个别检查。','同伴互相指出一项姿势优点及改进方法。','铅笔、姿势图','自我管理'),
'4.1.2':('先空书再描写易错笔画，教师逐笔指引。','离开范写按笔顺独立写并检查。','田字格、笔画卡','细心'),
'4.1.3':('教师在田字格示范位置，学生先描后写。','独立写一个同结构的已学字并检查比例。','田字格、范字卡','书写规范'),
'4.1.4':('对照范字只找一处差异，教师示范如何修正。','自主比较两个作品并说明一项改进理由。','范字卡、田字格','自我评价'),
'4.2.1':('提供图画与两个词语提示，学生选择记录。','加一个已学词或图画细节并向同伴介绍。','图画纸、词卡','创意表达'),
'4.3.1':('先口述完整句，再用已学词和句式提示写句。','增加一个相关细节，读回句子并检查标点。','句式卡、书写纸','自主表达'),
}
def run(p,t,b=False,size=10):
    r=p.add_run(t);r.bold=b;r.font.name=FONT;r.font.size=Pt(size)
    r._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),FONT)
    return r
def para(parent,t,b=False,size=10,first=False,center=False):
    p=parent.paragraphs[0] if first else parent.add_paragraph()
    p.paragraph_format.space_after=Pt(1);p.paragraph_format.space_before=Pt(0);p.paragraph_format.line_spacing=1
    if center:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    run(p,t,b,size);return p
def shade(cell):
    a=OxmlElement('w:shd');a.set(qn('w:fill'),LIGHT);cell._tc.get_or_add_tcPr().append(a)
def setup(doc):
    s=doc.sections[0];s.page_width=Mm(210);s.page_height=Mm(297)
    s.left_margin=s.right_margin=Mm(11);s.top_margin=s.bottom_margin=Mm(10)
    st=doc.styles['Normal'];st.font.name=FONT;st.font.size=Pt(10)
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),FONT)
    st.paragraph_format.space_after=Pt(0)
    return s
def default_reflection(r):
    criteria = r['success_criteria'].rstrip('。')
    return f'___/___ 人达标（{criteria}）。\n___ 人需进一步指导。后续行动：____________。'
def rph_word(r,target,sk=None,sp=None,teacher=None):
    if sk is None or sp is None:_,_,sk,sp=load()
    teacher=teacher or {};doc=Document();setup(doc);doc.core_properties.title=r['title'];doc.core_properties.subject='KP2027 Bahasa Cina SJKC Tahun 1'
    para(doc,'Rancangan Pengajaran Harian 每日教学计划',True,15,center=True)
    para(doc,'DRAF SEMAKAN AKADEMIK / 审核稿',True,9,center=True)
    t=doc.add_table(1,2);t.style='Table Grid';t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    widths=(48,140)
    for c,w in zip(t.columns,widths):c.width=Mm(w)
    def row_setup(row):
        for c,w in zip(row.cells,widths):
            c.width=Mm(w);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    row_setup(t.rows[0]);l,v=t.rows[0].cells;shade(l);shade(v)
    for i,k in enumerate(('Kelas','Tarikh','Masa','Bil. Murid')):para(l,k+': '+str(teacher.get(k) or '________'),first=i==0)
    para(v,'Bahasa Cina SJKC Tahun 1 / 一年级华文',False,10,True)
    para(v,f"第{r['unit_index']}单元：{r['unit']}",False,10);para(v,r['title'],True,12)
    def add(label,entries):
        row=t.add_row();row_setup(row);l,v=row.cells;shade(l);para(l,label,True,10,True)
        for i,(s,b) in enumerate(entries):para(v,s,b,10,i==0)
    a,b=r['printed_pages']; pages=str(a) if a==b else f'{a}–{b}'
    add('课本 / Buku Teks',[('语航家，第'+pages+'页（印刷页码）',False)])
    add('内容标准 / Standard Kandungan',[(x+' '+sk[x],False) for x in r['sk']])
    add('学习标准 / Standard Pembelajaran',[(x+' '+sp[x],False) for x in r['sp']])
    add('学习目标 / Objektif',[('学生能够'+r['objective']+'。',False)])
    add('达标证据 / Kriteria Kejayaan',[(r['success_criteria']+'。',False)])
    first,second,third,close=[x['text'].rstrip('。') for x in r['activity']]
    p=r['sp'][0];rem,enr,bbm,emk=SUPPORT[p]
    if r.get('core_id',r['pdp'])==36 and r.get('kind','core')=='core':
        second='教师自制四页图画书：同学抢文具；孩子说“不”；孩子走向老师；老师协助解决。逐页观察并配相应句子'
    add('导入 / Set Induksi',[('1. '+first+'，学生说出已知内容或示范所见。',False)])
    add('主要活动 / Aktiviti Utama',[
        ('Aktiviti 1：示范与引导',True),('1. '+second+'。',False),
        ('2. 教师检查学生的理解，针对错误即时示范。',False),
        ('Aktiviti 2：实践与交流',True),('1. '+third+'。',False),
        ('2. 同桌交换角色或作品，以学习目标互相检查。',False),
        ('Aktiviti 3：个人应用与评价',True),('1. 学生独立完成：'+r['success_criteria']+'。',False),
        ('2. 教师按达标证据逐项记录并给予反馈。',False)])
    add('总结 / Penutup',[('1. '+close+'。',False)])
    add('补救 / Pemulihan',[(rem,False)])
    add('增广 / Pengayaan',[(enr,False)])
    add('BBM · EMK · PAK21',[('BBM：语航家、'+bbm+'；EMK：'+emk+'；PAK21：同伴互学与交流。',False)])
    add('评价 / Pentaksiran',[(r['assessment']['method']+'；证据：'+r['assessment']['evidence']+'。',False)])
    if '4.3.1' in r['sp']:add('实施说明',[('本标准仅在下半年实施。',False)])
    add('Refleksi',[(teacher.get('Refleksi') or default_reflection(r),False)])
    doc.save(target)
def norm(x):return re.sub(r'\s+','',x)
def validate_pdf(path,r,sk,sp):
    import fitz
    with fitz.open(path) as d:
        assert len(d)==1,(r['pdp'],len(d))
        p=d[0];t=norm(p.get_text())
        assert abs(p.rect.width-595.28)<2 and abs(p.rect.height-841.89)<2
        for val in [r['title'],r['objective'],r['success_criteria'],*map(sk.get,r['sk']),*map(sp.get,r['sp']),'Aktiviti 1','Aktiviti 2','Aktiviti 3','Pemulihan','Pengayaan','Refleksi','审核稿']:
            assert norm(val) in t,(r['pdp'],val)
        assert norm(default_reflection(r)) in t,(r['pdp'],'criterion-linked reflection')
        assert '�' not in t
        assert all(4<=b[0] and 4<=b[1] and b[2]<=p.rect.width-4 and b[3]<=p.rect.height-4 for b in p.get_text('blocks'))
def build(out):
    _,rows,sk,sp=load();word=out/'Word';pdf=out/'PDF'
    word.mkdir(parents=True,exist_ok=True);pdf.mkdir(parents=True,exist_ok=True)
    paths=[]
    for r in rows:
        p=word/f'{PREFIX}_PDP{r["pdp"]:03d}.docx';rph_word(r,p,sk,sp);paths.append(p)
    soffice=os.environ.get('SOFFICE') or shutil.which('libreoffice') or shutil.which('soffice')
    if not soffice:raise RuntimeError('LibreOffice required')
    with tempfile.TemporaryDirectory(prefix='bc-sjkc-') as tmp:
        for start in range(0,len(paths),12):
            profile=(Path(tmp)/str(start)).as_uri()
            subprocess.run([soffice,'-env:UserInstallation='+profile,'--headless','--convert-to','pdf','--outdir',str(pdf),*map(str,paths[start:start+12])],check=True,timeout=180,capture_output=True)
    for r,p in zip(rows,paths):validate_pdf(pdf/(p.stem+'.pdf'),r,sk,sp)
    files=sorted([*word.glob('*.docx'),*pdf.glob('*.pdf')])
    assert len(files)==174
    (out/'manifest.json').write_text(json.dumps({'status':'QA_HOLD','ready':False,'core_rph':87,'annual_schedule_verified':False,'pdf_from_word':True,'files':[{'file':str(f.relative_to(out)),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in files]},indent=2)+'\n')
    print('KP2027_BC_SJKC_WORD_FIRST_QA_OK CORE_RPH=87 WORD=87 PDF=87')
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);args=a.parse_args();build(args.output.resolve())
