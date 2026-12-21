"""Exercise the real Web route with an isolated account and native Word fixture."""
from io import BytesIO
import unittest
from unittest.mock import patch

from docx import Document
from flask import Flask, jsonify
from reportlab.pdfgen import canvas

from tests.test_moral_m96_t2_paired_word import cell_map, source, OLD_ACT, MANUAL
from tests.test_moral_m96_web_reflection import _selection
from web.moral_m96_t2_paired_word import FLAG
from web.unified_rph_web import create_blueprint, source_records


class MoralPairedWebHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Flask(__name__)
        app.testing = True
        app.register_blueprint(create_blueprint())
        cls.client = app.test_client()

    def args(self, n):
        row = source_records(2, "MORAL")[n-1]
        return dict(year=2, subject="MORAL", unit=row["unit"], lesson=row["token"])

    def native_word(self, selected, fmt):
        self.assertEqual(fmt, "word")
        n = selected["lesson"]
        self.assertEqual(selected["selection"], f"m96-2-{n:03d}")
        return source({**_selection(2,n), "teacher": selected["teacher"]})

    def test_enabled_word_pdf_and_manual(self):
        def fixture_pdf(raw, *_args, **_kwargs):
            result = BytesIO()
            doc = Document(BytesIO(raw))
            c = canvas.Canvas(result)
            c.drawString(40,780,cell_map(doc)["Kriteria Kejayaan"])
            c.save()
            return result.getvalue()
        with patch.dict("os.environ", {FLAG: "1"}), \
             patch("web.unified_rph_web._account", return_value=({"telegram_user_id": 123}, None)), \
             patch("web.unified_rph_web._has_paid_access", return_value=True), \
             patch("web.native_telegram_rph_client.request_native_rph", side_effect=self.native_word) as native, \
             patch("web.rpt_word_master_remote.convert", side_effect=fixture_pdf) as convert:
            for n in (4, 6):
                with self.subTest(n=n):
                    args=self.args(n)
                    word=self.client.get("/api/web/rph/word", query_string=args)
                    self.assertEqual(word.status_code,200)
                    doc=Document(BytesIO(word.data))
                    self.assertIn("Aktiviti 3:",doc.tables[2].cell(2,1).text)
                    self.assertIn("Kelas\t:",doc.tables[0].cell(0,1).text)
                    pdf=self.client.get("/api/web/rph/pdf",query_string=args)
                    self.assertEqual(pdf.status_code,200)
                    self.assertTrue(pdf.data.startswith(b"%PDF-"))
                    via_pdf=Document(BytesIO(convert.call_args.args[0]))
                    self.assertEqual(via_pdf.element.xml,doc.element.xml)
                    manual=self.client.post("/api/web/rph/word",query_string=args,json={"reflection":MANUAL})
                    self.assertEqual(manual.status_code,200)
                    parsed=Document(BytesIO(manual.data))
                    self.assertEqual(parsed.tables[3].cell(0,1).text,MANUAL)
            self.assertEqual(native.call_count,6)
            self.assertEqual(convert.call_count,2)

    def test_off_flag_and_guest_do_not_use_paired_words(self):
        with patch.dict("os.environ",{FLAG:"0"}), \
             patch("web.unified_rph_web._account", return_value=({"telegram_user_id": 123}, None)), \
             patch("web.unified_rph_web._has_paid_access", return_value=True), \
             patch("web.native_telegram_rph_client.request_native_rph", side_effect=self.native_word):
            word=self.client.get("/api/web/rph/word",query_string=self.args(4))
            self.assertEqual(word.status_code,200)
            self.assertEqual(Document(BytesIO(word.data)).tables[2].cell(2,1).text,OLD_ACT)
        with patch.dict("os.environ",{FLAG:"1"}), \
             patch("web.unified_rph_web._account", side_effect=lambda: (None, (jsonify(error="Log masuk diperlukan"), 401))), \
             patch("web.native_telegram_rph_client.request_native_rph") as native:
            response=self.client.get("/api/web/rph/word",query_string=self.args(4))
            self.assertEqual(response.status_code,401)
            native.assert_not_called()


if __name__ == "__main__":
    unittest.main()
