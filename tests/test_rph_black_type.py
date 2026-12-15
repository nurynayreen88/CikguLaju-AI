import os
import unittest
from unittest.mock import patch
from docx import Document
from docx.shared import Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from web import rph_black_type as policy


class TypePolicy(unittest.TestCase):
    def fixture(self, title, fill):
        d=Document()
        d.add_paragraph(title).runs[0].font.size=Pt(14)
        tbl=d.add_table(rows=3,cols=2)
        p=tbl.cell(0,0).paragraphs[0]
        p.add_run('Standard Pembelajaran').bold=True
        shade=OxmlElement('w:shd');shade.set(qn('w:fill'),fill)
        tbl.cell(0,0)._tc.get_or_add_tcPr().append(shade)
        r=tbl.cell(0,1).paragraphs[0].add_run('Kandungan اصل kekal')
        r.font.color.rgb=RGBColor(80,30,127)
        rtl=OxmlElement('w:rtl'); r._r.get_or_add_rPr().append(rtl)
        tbl.cell(1,0).text='Refleksi'
        tbl.cell(1,1).text='Susulan 2 murid'
        c=tbl.cell(2,1).paragraphs[0]
        h=OxmlElement('w:hyperlink');link=OxmlElement('w:r')
        tx=OxmlElement('w:t');tx.text='Buku teks muka surat 24'
        link.append(tx);h.append(link);c._p.append(h)
        d.sections[0].footer.paragraphs[0].add_run('Nota kaki tetap')
        return d

    def test_three_subject_palettes_content_links_and_rtl_are_preserved(self):
        for title,fill in [('RANCANGAN PENGAJARAN HARIAN','E4F1E5'),
                           ('DAILY LESSON PLAN','F2EAF6'),('RANCANGAN PENGAJARAN HARIAN','F4E6EB')]:
            d=self.fixture(title,fill)
            before=tuple(d.element.xpath('.//w:t/text()'))
            q=lambda path: [n.get(qn('w:val')) for n in d.element.xpath(path)]
            with patch.dict(os.environ,{policy.FLAG:'1'}):
                policy.apply(d); stage1=d.element.xml
                policy.apply(d)
                self.assertEqual(stage1,d.element.xml)
            self.assertEqual(before,tuple(d.element.xpath('.//w:t/text()')))
            self.assertEqual(d.element.xpath('.//w:shd')[0].get(qn('w:fill')),fill)
            self.assertEqual(len(d.element.xpath('.//w:rtl')),1)
            self.assertEqual(len(d.element.xpath('.//w:hyperlink')),1)
            self.assertEqual(len(d.element.xpath('.//w:rPr/w:b')),1)
            self.assertEqual(set(q('.//w:r[w:t]/w:rPr/w:color')),{'000000'})
            self.assertEqual(set(q('.//w:r[w:t]/w:rPr/w:sz')),{'26','19','17'})

    def test_switch_off_leaves_everything_untouched(self):
        d=self.fixture('DAILY LESSON PLAN','F2EAF6')
        before=d.element.xml
        with patch.dict(os.environ,{policy.FLAG:'0'}):
            policy.apply(d)
        self.assertEqual(before,d.element.xml)
