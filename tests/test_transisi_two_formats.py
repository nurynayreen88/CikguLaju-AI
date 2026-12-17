from io import BytesIO
from zipfile import ZipFile
import unittest

import fitz
from docx import Document

from web.transisi_format_addon import BOOK, COMBINED, SHEET_DIR, WEEKLY, WORD_DIR, append_formats


def fixture(bad=False):
    b = BytesIO()
    with ZipFile(b,"w") as z, fitz.open() as book:
        book.new_page()
        toc=[]
        for w,count in enumerate([33,31,36,33],1):
            doc=Document()
            doc.add_paragraph(f"Minggu {w}")
            toc.extend([[1,f"Minggu {w}",len(book)+1],[2,"Bahasa Melayu",len(book)+1]])
            for p in range(1,count+1):
                title=f"Contoh tajuk {w} nombor {p}"
                doc.add_page_break()
                doc.add_paragraph("Rancangan Pengajaran Harian")
                cell=doc.add_table(rows=1,cols=1).cell(0,0)
                address=len(book)+1
                cell.text=f"Subjek : Bahasa Melayu\nTahun : 1 SK\nTajuk : {title}\nMinggu {w} | PdP {p:02d}\nModul murid : hlm. {address}"
                pdf=book.new_page()
                pdf.insert_text((40,50),title)
                toc.append([3,title,address])
            raw=BytesIO()
            doc.save(raw)
            z.writestr(f"RPH Word mengikut minggu/{WEEKLY.format(w)}",raw.getvalue())
        book.set_toc(toc)
        z.writestr("Lembaran murid/" + (BOOK if not bad else "old.pdf"),book.tobytes())
        z.writestr("Bahan tambahan asal.txt","do not overwrite")
    return b


class TestTransisiTwoFormats(unittest.TestCase):
    def test_two_formats_for_each_with_originals_preserved(self):
        original=fixture()
        baseline=original.getvalue()
        delivered,length=append_formats(original,len(baseline))
        with delivered, ZipFile(delivered) as result, ZipFile(BytesIO(baseline)) as old:
            self.assertGreater(length,len(baseline))
            self.assertIsNone(result.testzip())
            self.assertEqual(sum(n.startswith(WORD_DIR) for n in result.namelist()),133)
            self.assertEqual(sum(n.startswith(SHEET_DIR) for n in result.namelist()),133)
            self.assertEqual(len(Document(BytesIO(result.read(COMBINED))).tables),133)
            word=Document(BytesIO(result.read(WORD_DIR+"RPH-Transisi-SK-Bahasa-Melayu-M4-BM-33.docx")))
            self.assertIn("Contoh tajuk 4 nombor 33",word.tables[0].cell(0,0).text)
            with fitz.open(stream=result.read(SHEET_DIR+"Lembaran-Transisi-SK-M4-BM-33.pdf"),filetype="pdf") as page:
                self.assertEqual(len(page),1)
                self.assertIn("Contoh tajuk 4 nombor 33",page[0].get_text())
            self.assertTrue(all(result.read(n)==old.read(n) for n in old.namelist()))

    def test_mismatched_source_preserves_original_delivery(self):
        original=fixture(bad=True)
        baseline=original.getvalue()
        delivered,length=append_formats(original,len(baseline))
        self.assertIs(delivered,original)
        self.assertEqual(delivered.read(),baseline)
        self.assertEqual(length,len(baseline))
