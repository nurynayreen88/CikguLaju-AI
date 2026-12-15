from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from flask import Blueprint, Flask

from web import transisi_sk_133 as edition
from test_transisi_teacher_fields import make_master, PAYLOAD


class TeacherFieldsRoutes(TestCase):
    key = "/pdp/M1-AM-01/"
    origin = "https://example.test"

    def setUp(self):
        app = Flask(__name__)
        bp = Blueprint("transisi", __name__)
        self.paid, self.admin = 200, 403
        edition.register(bp, lambda: self.paid, lambda: self.admin)
        app.register_blueprint(bp)
        self.client = app.test_client()
        self.raw = make_master()

        def apply(node):
            p = node.start()
            self.addCleanup(node.stop)
            return p
        apply(patch.object(edition, "published", return_value=True))
        self.read = apply(patch.object(edition, "_read_member", return_value=self.raw))
        apply(patch.object(edition, "manifest", return_value={"rows": [{"id": "M1-AM-01", "subject": "Alam dan Manusia"}]}))

    def download(self, fmt="word", json=PAYLOAD, origin=origin, args=""):
        return self.client.post(edition.PREFIX+self.key+fmt+args, json=json,
                                base_url=self.origin, headers={"Origin": origin})

    def test_post_preserves_static_master_on_get(self):
        resp = self.download()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers["Cache-Control"], "private, no-store")
        self.assertEqual(resp.headers["Content-Disposition"],
                         "attachment; filename=RPH-Transisi-SK-Alam-dan-Manusia-M1-AM-01.docx")
        text = Document(BytesIO(resp.data)).tables[0].cell(1,0).text
        self.assertIn("1 Ujian", text)
        plain = self.client.get(edition.PREFIX+self.key+"word", base_url=self.origin)
        self.assertEqual(plain.data, self.raw)
        self.assertEqual(plain.headers["Content-Disposition"], resp.headers["Content-Disposition"])

    def test_post_cannot_skip_access_or_change_release(self):
        self.paid = 401
        self.assertEqual(self.download().status_code, 401)
        self.paid = 403
        self.assertEqual(self.download().status_code, 403)
        self.paid = 200
        self.assertEqual(self.download(args="?edisi=semakan").status_code, 403)
        self.assertEqual(self.download(args="?edisi=other").status_code, 400)
        self.read.assert_not_called()

    def test_rejects_cross_origin_bad_payload_and_bad_mime(self):
        self.assertEqual(self.download(origin="https://other.test").status_code, 403)
        self.assertEqual(self.download(json=PAYLOAD|{"date":"not a date"}).status_code, 400)
        self.assertEqual(self.download(json=PAYLOAD|{"class_name":"x"*3000}).status_code, 400)
        self.assertEqual(self.download(fmt="lembaran").status_code, 405)
        self.read.assert_not_called()

    def test_pdf_dispatch_converts_the_personalized_word(self):
        with patch("web.transisi_teacher_fields.pdf", return_value=b"%PDF-sample") as convert:
            resp = self.download(fmt="pdf")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.mimetype, "application/pdf")
        self.assertEqual(resp.headers["Content-Disposition"],
                         "attachment; filename=RPH-Transisi-SK-M1-AM-01.pdf")
        customized, fields = convert.call_args.args
        self.assertEqual(fields["Bil. murid:"], "24")
        self.assertIn("1 Ujian",Document(BytesIO(customized)).tables[0].cell(1,0).text)
