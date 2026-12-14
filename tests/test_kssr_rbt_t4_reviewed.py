import unittest
from unittest.mock import patch
from web import kssr_rbt_t4_reviewed as rbt

class ReviewedRBT(unittest.TestCase):
    def test_exact_scope_and_catalogue(self):
        with patch.object(rbt,"_rows",return_value=[{}]*8):
            self.assertTrue(rbt.ready(4))
            self.assertTrue(rbt.ready(5))
            self.assertTrue(rbt.ready(6))
            self.assertFalse(rbt.ready(3))
        items=[x for u in rbt.choices() for x in rbt.choices(u["value"])]
        self.assertEqual(len(items),32)
        self.assertEqual(len({x["value"] for x in items}),32)
        with self.assertRaises(rbt.NativeRPHUnavailable):
            rbt.selection("u99","001")

    def test_draft_or_error_keeps_legacy(self):
        with patch.object(rbt,"_rows",side_effect=lambda year:[{}]*8 if year==4 else []):
            self.assertTrue(rbt.ready(4))
            self.assertFalse(rbt.ready(5))
            self.assertFalse(rbt.ready(6))
        with patch.object(rbt,"_rows",side_effect=ValueError("mismatched pin")):
            self.assertFalse(rbt.ready(4))

    def test_wrong_subject_is_rejected_before_storage(self):
        with patch.object(rbt,"_rows") as rows:
            with self.assertRaises(rbt.NativeRPHUnavailable):
                rbt.document({"year":4,"subject":"MUZIK","source":rbt.SOURCE},"word")
            rows.assert_not_called()

    def test_word_personalization_preserves_only_reserved_fields(self):
        from io import BytesIO
        from zipfile import ZipFile
        from docx import Document
        doc = Document()
        header = doc.add_table(rows=1, cols=2)
        header.cell(0, 0).text = "Reka Bentuk dan Teknologi"
        panel = header.cell(0, 1)
        panel.text = "Maklumat Kelas"
        for label in ("Kelas","Tarikh","Hari","Masa","Bil. Murid"):
            panel.add_paragraph(label+": ___")
        lesson = doc.add_table(rows=1, cols=2)
        lesson.cell(0, 0).text = "Aktiviti 1"
        lesson.cell(0, 1).text = "Kenal pasti tiga simbol keselamatan."
        reflect = doc.add_table(rows=1, cols=2)
        reflect.cell(0, 0).text = "Refleksi"
        reflect.cell(0, 1).text = "_____ murid menguasai."
        reflect.cell(0, 1).add_paragraph("_____ murid belum menguasai.")
        stream = BytesIO()
        doc.save(stream)
        raw = stream.getvalue()
        fields = {"class":"","date":"","time":"","students":"","reflection":""}
        self.assertIs(rbt.personalize(raw, fields), raw)
        change = rbt.personalize(raw, {"class":"4 A & B","date":"2027-02-03","time":"8.00–9.00","students":"26","reflection":"25 murid menguasai.\nSeorang dibimbing."})
        with ZipFile(BytesIO(raw)) as old, ZipFile(BytesIO(change)) as new:
            self.assertEqual(old.namelist(),new.namelist())
            for name in old.namelist():
                if name!="word/document.xml":
                    self.assertEqual(old.read(name),new.read(name))
        result=Document(BytesIO(change))
        self.assertEqual([p.text for p in result.tables[0].cell(0,1).paragraphs], [
            "Maklumat Kelas","Kelas: 4 A & B","Tarikh: 2027-02-03","Hari: Rabu",
            "Masa: 8.00–9.00","Bil. Murid: 26"])
        self.assertEqual(result.tables[1].cell(0,1).text,"Kenal pasti tiga simbol keselamatan.")
        self.assertEqual(result.tables[-1].cell(0,1).text,"25 murid menguasai.\nSeorang dibimbing.")
        changed_header = doc.tables[0].cell(0,1)
        changed_header.paragraphs[0].text = "Kotak tidak dikenali"
        stream = BytesIO()
        doc.save(stream)
        with self.assertRaises(ValueError):
            rbt.personalize(stream.getvalue(), {**fields,"class":"4 A"})

    def test_reviewed_header_alignment_blank_and_filled_word_pdf(self):
        from io import BytesIO
        from docx import Document
        from docx.shared import Pt

        def fixture(subject,unit):
            doc=Document()
            header=doc.add_table(rows=1,cols=2)
            left,right=header.rows[0].cells
            left.text=subject
            left.paragraphs[0].runs[0].bold=True
            for line in ("Tahun 5",unit,"Tajuk: Latihan"):
                left.add_paragraph(line)
            right.text="Maklumat Kelas"
            for field in ("Kelas","Tarikh","Hari","Masa","Bil. Murid"):
                right.add_paragraph(field+": ___________")
            body=doc.add_table(rows=1,cols=2)
            body.cell(0,0).text="Refleksi"
            body.cell(0,1).text="_____ murid menguasai."
            body.cell(0,1).add_paragraph("_____ murid belum menguasai.")
            data=BytesIO();doc.save(data)
            return data.getvalue()

        blank={"class":"","date":"","time":"","students":"","reflection":""}
        full={**blank,"class":"5 Bestari","date":"2027-02-03","time":"9:00 – 10:00","students":"27"}
        for sub,unit in (("Reka Bentuk dan Teknologi","Unit 1: Teknologi"),("Pendidikan Muzik","Unit: Kami Suka Sayur")):
            raw=fixture(sub,unit)
            def asset(fmt):
                self.assertEqual(fmt,"docx")
                return raw
            with self.subTest(subject=sub),patch.object(rbt,"_office_pdf",return_value=b"%PDF-test") as converter:
                rbt._blank_aligned_pdf.cache_clear()
                self.addCleanup(rbt._blank_aligned_pdf.cache_clear)
                for fields in (blank,full):
                    a=rbt.format_reviewed_document(asset,fields,"word").getvalue()
                    self.assertEqual(rbt.format_reviewed_document(asset,fields,"pdf").getvalue(),b"%PDF-test")
                    p=rbt.format_reviewed_document(asset,fields,"pdf")
                    if fields is blank:
                        self.assertEqual(converter.call_count,1)
                    w=Document(BytesIO(a))
                    left,right=w.tables[0].rows[0].cells
                    self.assertEqual([x.text for x in left.paragraphs],["Subjek\t: "+sub,"Tahun\t: 5",unit.replace(":","\t:",1),"Tajuk\t: Latihan"])
                    self.assertTrue(left.paragraphs[0].runs[0].bold)
                    for cell,skip,pt in ((left,0,52),(right,1,58)):
                        for row in cell.paragraphs[skip:]:
                            self.assertEqual(row.paragraph_format.tab_stops[0].position,Pt(pt))
                    v=[x.text for x in right.paragraphs[1:]]
                    if fields is blank:
                        self.assertEqual(v,[x+"\t:" for x in ("Kelas","Tarikh","Hari","Masa","Bil. Murid")])
                    else:
                        self.assertEqual(v,["Kelas\t: 5 Bestari","Tarikh\t: 2027-02-03","Hari\t: Rabu","Masa\t: 9:00 – 10:00","Bil. Murid\t: 27"])
                    pdf_word=Document(BytesIO(converter.call_args.args[0]))
                    self.assertEqual([row.text for row in pdf_word.tables[0].rows[0].cells[-1].paragraphs],
                                     ["Maklumat Kelas",*v])
                    self.assertEqual(w.tables[1].cell(0,1).text,"_____ murid menguasai.\n_____ murid belum menguasai.")

    def test_metadata_unrecognized_shapes_preserve_approved_master(self):
        from io import BytesIO
        from docx import Document
        doc=Document()
        doc.add_paragraph("Fail lain tidak diubah.")
        f=BytesIO();doc.save(f); raw=f.getvalue()
        self.assertIs(rbt.align_metadata(raw),raw)
        fields={"class":"","date":"","time":"","students":"","reflection":""}
        self.assertEqual(rbt.format_reviewed_document(
            lambda k: {"docx":raw,"pdf":b"%PDF-original"}[k],fields,"pdf").getvalue(),b"%PDF-original")

    def test_muzik_year2_reflection_uses_same_word_master_for_pdf(self):
        from io import BytesIO
        from docx import Document
        from web.kssr_muzik_reviewed_reflection import format_music, normalize_auto_reflection
        doc=Document()
        table=doc.add_table(rows=1,cols=2)
        left,right=table.rows[0].cells
        left.text="Pendidikan Muzik"
        for line in ("Tahun 2","Unit: Kami Suka Sayur","Tajuk: Nyanyian dua tempo"):
            left.add_paragraph(line)
        right.text="Maklumat Kelas"
        for label in ("Kelas","Tarikh","Hari","Masa","Bil. Murid"):
            right.add_paragraph(label+": ___")
        c=doc.add_table(rows=3,cols=2)
        c.cell(0,0).text="Kriteria Kejayaan"
        criterion="Murid menyanyi motif pada dua tempo mengikut isyarat."
        c.cell(0,1).text=criterion
        c.cell(1,0).text="Aktiviti 3"
        c.cell(1,1).text="1. Murid menyanyi pada tempo yang ditunjukkan.\n2. Guru merekod pertukaran."
        c.cell(2,0).text="Refleksi"
        c.cell(2,1).text="___ / ___ murid menyanyi pada dua tempo."
        c.cell(2,1).add_paragraph("___ murid belum menguasai. Susulan: Guru beri isyarat visual.")
        stream=BytesIO();doc.save(stream);raw=stream.getvalue()
        def asset(kind):
            return {"docx":raw,"pdf":b"%PDF-original"}[kind]
        fields={"class":"","date":"","time":"","students":"","reflection":""}
        with patch.object(rbt,"_office_pdf",return_value=b"%PDF-test") as convert:
            for f in (fields,{**fields,"class":"2 Cemerlang","date":"2027-02-02"},
                      {**fields,"reflection":"Catatan guru: 10 orang perlu bimbingan."}):
                word=format_music(asset,f,"word",2).getvalue()
                self.assertEqual(format_music(asset,f,"pdf",2).getvalue(),b"%PDF-test")
                docx,pdf_master=[Document(BytesIO(x)) for x in (word,convert.call_args.args[0])]
                self.assertEqual(docx.tables[-1].cell(2,1).text,pdf_master.tables[-1].cell(2,1).text)
                self.assertEqual(docx.tables[-1].cell(1,1).text,c.cell(1,1).text)
                if f["reflection"]:
                    self.assertEqual(docx.tables[-1].cell(2,1).text,f["reflection"])
                else:
                    self.assertEqual(docx.tables[-1].cell(2,1).text.splitlines(),[
                        "Kriteria kejayaan: "+criterion,
                        "Bilangan murid menguasai: ",
                        "Bilangan murid belum menguasai: ",
                        "Tindakan susulan: Guru beri isyarat visual."])
                if f["date"]:
                    self.assertEqual(docx.tables[0].cell(0,1).paragraphs[3].text,"Hari\t: Selasa")
        left.paragraphs[1].text="Tahun 3"
        stream=BytesIO();doc.save(stream);other=stream.getvalue()
        self.assertIs(normalize_auto_reflection(other,2),other)
        for year in (3,4,5,6):
            left.paragraphs[1].text = f"Tahun {year}"
            stream = BytesIO(); doc.save(stream)
            self.assertIsNot(normalize_auto_reflection(stream.getvalue(),year),stream.getvalue())
            self.assertIn("Bilangan murid menguasai:", Document(BytesIO(normalize_auto_reflection(stream.getvalue(),year))).tables[-1].cell(2,1).text)

    def test_rbt_reviewed_reflection_preserves_remediation_and_manual(self):
        from io import BytesIO
        from docx import Document
        from web.kssr_muzik_reviewed_reflection import format_rbt, normalize_auto_reflection
        teacher={"class":"","date":"","time":"","students":"","reflection":""}
        for year in (4,5,6):
            d=Document()
            left,right=d.add_table(rows=1,cols=2).rows[0].cells
            left.text="Reka Bentuk dan Teknologi"
            for line in (f"Tahun {year}","Unit: Reka Bentuk","Tajuk: Lakaran"):
                left.add_paragraph(line)
            right.text="Maklumat Kelas"
            for label in ("Kelas","Tarikh","Hari","Masa","Bil. Murid"):
                right.add_paragraph(label+": ___")
            tab=d.add_table(rows=3,cols=2)
            tab.cell(0,0).text="Kriteria Kejayaan"
            tab.cell(0,1).text="Murid melakar dua bentuk mengikut ciri yang ditetapkan."
            tab.cell(1,0).text="Aktiviti 3"
            tab.cell(1,1).text="1. Murid membandingkan dua lakaran.\n2. Guru menyemak ciri."
            tab.cell(2,0).text="Refleksi"
            tab.cell(2,1).text="___ / ___ murid melakar dua bentuk."
            tab.cell(2,1).add_paragraph("___ murid belum menguasai. Susulan: Guru bimbing lakaran satu demi satu.")
            buf=BytesIO();d.save(buf);raw=buf.getvalue()
            self.assertIs(normalize_auto_reflection(raw,year),raw)
            self.assertIs(normalize_auto_reflection(raw,year+3,"Reka Bentuk dan Teknologi"),raw)
            for fields in (teacher,{**teacher,"class":f"{year} Amanah","date":"2027-02-02"},{**teacher,"reflection":"Catatan manual cikgu."}):
                with patch.object(rbt,"_office_pdf",return_value=b"%PDF-test") as convert:
                    word=format_rbt(lambda kind:raw,fields,"word",year).getvalue()
                    self.assertEqual(format_rbt(lambda kind:raw,fields,"pdf",year).getvalue(),b"%PDF-test")
                    new=Document(BytesIO(word));master=Document(BytesIO(convert.call_args.args[0]))
                    self.assertEqual(new.tables[-1].cell(2,1).text,master.tables[-1].cell(2,1).text)
                    self.assertEqual(new.tables[-1].cell(1,1).text,tab.cell(1,1).text)
                    if fields["reflection"]:
                        self.assertEqual(new.tables[-1].cell(2,1).text,fields["reflection"])
                    else:
                        self.assertEqual(new.tables[-1].cell(2,1).text.splitlines(),[
                            "Kriteria kejayaan: Murid melakar dua bentuk mengikut ciri yang ditetapkan.",
                            "Bilangan murid menguasai: ",
                            "Bilangan murid belum menguasai: ",
                            "Tindakan susulan: Guru bimbing lakaran satu demi satu."])
                    if fields["date"]:
                        self.assertEqual(new.tables[0].cell(0,1).paragraphs[3].text,"Hari\t: Selasa")
