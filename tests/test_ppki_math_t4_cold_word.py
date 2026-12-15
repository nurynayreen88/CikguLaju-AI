import unittest
import io
import zipfile
import sys
from web import ppki_math_t4_teacher_fields as fields

class ColdWordTest(unittest.TestCase):
    def test_rph_edit_escapes_values_without_loading_document_renderer(self):
        p=lambda text: '<w:p><w:r><w:t>'+text+'</w:t></w:r></w:p>'
        h=p("Maklumat Kelas")+''.join('<w:p><w:pPr><w:tabs><w:tab/></w:tabs></w:pPr><w:r><w:t>'+k+'</w:t><w:tab/><w:t>:</w:t></w:r></w:p>' for k in fields.LABELS)
        rows=lambda a,b: '<w:tr><w:tc>'+a+'</w:tc><w:tc>'+b+'</w:tc></w:tr>'
        inner='<w:tbl>'+rows(p("Matematik"),h)+'</w:tbl><w:tbl/><w:tbl/><w:tbl>'+rows(p("Refleksi"),p("Asal"))+'</w:tbl>'
        xml='<w:document xmlns:w="'+fields.W+'"><w:body>'+inner+'</w:body></w:document>'
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as source:
            source.writestr('word/document.xml',xml)
            source.writestr('word/styles.xml',b"untouched")
        values={"Kelas:":"4 A & B","Tarikh:":"08/03/2027","Masa:":"","Bil. Murid:":"5","_reflection_mode":"manual","_reflection":"Baris satu\nBaris dua"}
        before=sys.modules.get("docx")
        data=fields.fill_word(stream.getvalue(),values)
        self.assertIs(sys.modules.get("docx"),before)
        with zipfile.ZipFile(io.BytesIO(data)) as doc:
            self.assertEqual(doc.read('word/styles.xml'),b"untouched")
            content=doc.read('word/document.xml')
            self.assertIn(b'4 A &amp; B',content)
            self.assertIn(b'Isnin',content)
            self.assertIn(b'<w:br/>',content)
            self.assertNotIn(b'>Asal<',content)
