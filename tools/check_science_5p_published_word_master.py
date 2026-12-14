import os,re,subprocess,unicodedata
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
from io import BytesIO
from docx import Document
import fitz
from web import science_5p_published_word_master as master
from tools.science_5p_web_integration_qa_20261128 import render_selected
from tools.audit_science_native_5p_documents_20261128 import inventory,support_inventory
from PIL import Image
os.environ.update(CIKGULAJU_SCIENCE_5P_ENABLED="1",CIKGULAJU_RPH_SUBJECT_PALETTE="1")
actual=[]
def convert(raw,n,*,timeout):
    with TemporaryDirectory(prefix='science5p-a4-') as work:
        p=Path(work)
        (p/'master.docx').write_bytes(raw)
        subprocess.run(['soffice','-env:UserInstallation='+str((p/'profile').as_uri()),'--headless','--convert-to','pdf','--outdir',str(p),str(p/'master.docx')],check=True,timeout=timeout,capture_output=True)
        return (p/'master.pdf').read_bytes()
def tokens(t):
    return Counter(re.findall(r'\w+',unicodedata.normalize('NFKC',t).casefold()))
for year in (5,6):
    rows=inventory(year)
    support=support_inventory(year,rows)
    for row,person in [(rows[0],{}),(rows[-1],{"teacher_class":f"{year} Kreatif","teacher_date":"2027-01-12","teacher_start":"08:20","teacher_end":"09:20","teacher_students":"24","reflection_mode":"manual","reflection":"Murid menyemak dapatan dalam kumpulan dan mencatat bukti pemerhatian secara kendiri."})]:
        tag=row["lesson_id"]
        args=render_selected,year,row,support[tag]
        word=master.document(*args,'word',person)
        pdf=master.document(*args,'pdf',person,converter=convert)
        d=Document(BytesIO(word))
        assert 'E4F1E5' in d.element.xml
        with fitz.open(stream=pdf,filetype='pdf') as p:
            colors={''.join(f'{round(x*255):02X}' for x in a['fill']) for a in p[0].get_drawings() if a.get('fill') and len(a['fill'])==3}
            assert 'E4F1E5' in colors
            pdf_tokens=tokens(p[0].get_text())
            word_tokens=tokens(' '.join(d.element.xpath('.//w:t/text()')))
            assert pdf_tokens==word_tokens,(tag,word_tokens-pdf_tokens,pdf_tokens-word_tokens)
            pix=p[0].get_pixmap(matrix=fitz.Matrix(.60,.60))
            actual.append(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
        print(tag,'pasangan Word/PDF satu A4, teks dan palet sama',flush=True)
im=Image.new('RGB',(724,1020),'#c5cad4')
for i,pic in enumerate(actual):im.paste(pic,((i%2)*362,(i//2)*510))
im.save(Path(os.getenv('CIKGULAJU_SCIENCE_5P_QA_IMAGE','/tmp/QA-sains5p.jpg')),quality=92)
