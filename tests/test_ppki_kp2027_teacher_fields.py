from io import BytesIO
import unittest
from docx import Document
from web.ppki_kp2027_teacher_fields import HEADERS, TeacherFieldError, fill_word, needs_fields, validated_fields

def template(jawi):
    doc=Document()
    heading, labels, reflection=HEADERS[jawi]
    head=doc.add_table(rows=1,cols=2).cell(0,1)
    head.paragraphs[0].add_run(heading)
    for name in labels:
        head.add_paragraph().add_run(name+": _______")
    row=doc.add_table(rows=1,cols=2).rows[0]
    row.cells[0].text=reflection
    row.cells[1].text="Keep the original reflected criterion."
    out=BytesIO(); doc.save(out); return out.getvalue()

class Personalization(unittest.TestCase):
    def test_fields_and_preservation(self):
        fields=validated_fields(dict(teacher_class="1 Bestari",teacher_date="2027-02-04",
               teacher_start="08:10",teacher_end="08:40",teacher_students="8"))
        self.assertTrue(needs_fields(fields))
        self.assertFalse(needs_fields(validated_fields({})))
        for jawi,day in [(False,"Khamis"),(True,"خميس")]:
            raw=template(jawi)
            word,expected=fill_word(raw,fields,jawi=jawi)
            d=Document(BytesIO(word))
            self.assertEqual(expected,["1 Bestari","04/02/2027",day,"08:10 - 08:40","8"])
            self.assertTrue(all(x in d.tables[0].cell(0,1).text for x in expected))
            self.assertEqual(d.tables[1]._tbl.xml,Document(BytesIO(raw)).tables[1]._tbl.xml)
            manual=validated_fields({"reflection_mode":"manual","reflection":"Catat semula."})
            word,_=fill_word(raw,manual,jawi=jawi)
            self.assertEqual(Document(BytesIO(word)).tables[1].cell(0,1).text,"Catat semula.")
        with self.assertRaises(TeacherFieldError):
            validated_fields({"teacher_start":"11:00","teacher_end":"09:00"})
