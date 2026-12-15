"""Exactly 56 RPT PDF drafts across 12 subjects, free to authenticated users.

Synthetic files and monkeypatched account lookups; never touch production
user records or actual trial credits.
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Flask
from rpt_2027.matematik import sk_documents as math_sk
from web.rpt_2027_all_http import (
    SUBJECTS,expected_pairs,catalog_data,create_all_rpt_blueprint,pdf_path,pdf_ready
)

class WebRPT2027FiftySixQA(unittest.TestCase):
    def setUp(self):
        # The 56-source fixture builds only SK, SJK and DLP files.
        extensions = patch("web.rpt_2027_all_http.PPKI_FIXED_RPT", {})
        extensions.start()
        self.addCleanup(extensions.stop)
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.pdf=b"%PDF-"+b"x"*9000
        self.base=self.root/"web_2027_pdfs"
        self.base.mkdir()
        files={}
        for key in sorted(expected_pairs()):
            code,year=key.split(":")
            rel=f"{code}/tahun_{year}.pdf"
            dest=self.base/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(self.pdf)
            files[key]={"path":rel,"sha256":hashlib.sha256(self.pdf).hexdigest(),
                        "bytes":len(self.pdf),"pages":2,"status":"DRAF"}
        self.manifest={
            "version":1,"year":2027,"status":"DRAF_USER_VISIBLE_NOT_ACADEMIC_FINAL",
            "count":56,"files":files,
        }
        self._save()
        math_root = self.root / "matematik"
        math_root.mkdir()
        for year in (*math_sk.DIGESTS, *math_sk.DPK_DIGESTS):
            original = math_sk.document_path(year, dpk=year in math_sk.DPK_DIGESTS)
            (math_root / original.name).write_bytes(original.read_bytes())
        self.app=Flask(__name__)
        self.app.register_blueprint(create_all_rpt_blueprint(root=self.root))
        self.client=self.app.test_client()
    def tearDown(self):
        self.tmp.cleanup()
    def _save(self):
        (self.base/"manifest.json").write_text(json.dumps(self.manifest),encoding="utf-8")
    def test_published_dlp_years_do_not_change_legacy_manifest(self):
        folder = self.root / "dlp"
        folder.mkdir()
        files = {}
        for name in ("Science", "Mathematics"):
            for year in (2, 3, 4, 5, 6):
                path = folder / f"CikguLaju_RPT_DLP_2027_{name}_Year_{year}.pdf"
                path.write_bytes(b"%PDF-" + f"{name}{year}".encode() * 3000)
                files[(name.lower() + "_dlp", year)] = path.read_bytes()
        with (patch("web.rpt_2027_all_http._account", return_value=({"telegram_user_id":42}, None)),
              patch("web.rpt_2027_all_http._has_paid_access", side_effect=[False] + [True] * 10)):
            data = self.client.get("/api/rpt/2027/catalog").get_json()
            self.assertEqual(data["total_rpt"], 68)
            self.assertEqual(data["available_rpt"], 68)
            self.assertEqual(len(expected_pairs()), 56)
            for code in ("science_dlp", "mathematics_dlp"):
                entry = next(s for s in data["subjects"] if s["code"] == code)
                self.assertEqual([item["year_label"] for item in entry["years"]],
                                 ["Year 2", "Year 3", "Year 4", "Year 5", "Year 6"])
                for year in (2, 3, 4, 5, 6):
                    response = self.client.get(f"/api/rpt/2027/all/{code}/{year}.pdf")
                    self.assertEqual(response.data, files[code, year])
                    self.assertEqual(response.headers["X-RPT-Personalization-Allowed"], "1")
                    self.assertIn("attachment", response.headers["Content-Disposition"])
                self.assertEqual(self.client.get(f"/api/rpt/2027/all/{code}/1.pdf").status_code, 404)

    def test_all_56_files_and_25_language_choices_in_preparation(self):
        data=catalog_data(root=self.root,allowed=True)
        self.assertEqual(len(data["subjects"]),18)
        self.assertEqual(data["total_rpt"],58)
        self.assertEqual(data["available_rpt"],58)
        self.assertEqual(sum(len(x["years"]) for x in data["subjects"]),93)
        self.assertEqual(data["total_display_choices"],93)
        for year in (2, 3):
            choices = [row["code"] for row in data["subjects"]
                       if row["code"] in {"matematik","matematik_dpk"} and any(y["year"] == year for y in row["years"])]
            self.assertEqual(choices, ["matematik","matematik_dpk"])
            labels={row["code"]:row["label"] for row in data["subjects"]}
            self.assertEqual(labels["matematik"],"Matematik SK")
            self.assertEqual(labels["matematik_dpk"],"Matematik SK (DPK Edisi 3)")
        self.assertEqual(sum(y.get("coming_soon",False) and y["year"]>=2
                             for s in data["subjects"] for y in s["years"]),25)
        self.assertEqual(data["year1_coming_soon"],10)
        self.assertTrue(all(y["download_enabled"] and y["pdf_ready"]
                            for s in data["subjects"] for y in s["years"]
                            if y["year"]>=2 and not y.get("coming_soon")))
        self.assertEqual(len([y for s in data["subjects"] for y in s["years"]
                              if y["year"]==1]),10)
        self.assertTrue(all(not y["download_enabled"] and not y["pdf_ready"]
                            and y["status"].startswith("KP2027")
                            for s in data["subjects"] for y in s["years"] if y["year"]==1))
        self.assertEqual(set(SUBJECTS["rbt"][1]),{4,5,6})
        self.assertEqual(set(SUBJECTS["sejarah"][1]),{4,5,6})
        self.assertNotIn("sains:1",expected_pairs())
        self.assertTrue(pdf_ready("sains",6,root=self.root))
        self.assertFalse(pdf_ready("sains",1,root=self.root))
        self.assertNotIn(1,[r["year"] for x in data["subjects"] if x["code"]=="rbt" for r in x["years"]])
        self.assertNotIn(1,[r["year"] for x in data["subjects"] if x["code"]=="sejarah" for r in x["years"]])
        with self.assertRaises(ValueError):
            pdf_path("rbt",2,root=self.root)

    def test_matematik_sjkt_catalog_has_year_two_and_paid_word_pdf(self):
        from rpt_2027.sjkt.matematik.documents import CODE, document_path

        folder = self.root / "sjkt" / "matematik"
        folder.mkdir(parents=True)
        for fmt in ("pdf", "docx"):
            original = document_path(2, fmt)
            (folder / original.name).write_bytes(original.read_bytes())
        pdf_url = f"/api/rpt/2027/all/{CODE}/2.pdf"
        word_url = "/api/rpt/2027/sjkt/matematik/2.docx"
        with patch("web.rpt_2027_all_http._account", return_value=(None, ({"error": "Login"}, 401))):
            self.assertEqual(self.client.get(word_url).status_code, 401)
        with patch("web.rpt_2027_all_http._account", return_value=({"telegram_user_id": 42}, None)):
            with patch("web.rpt_2027_all_http._has_paid_access", return_value=False):
                self.assertEqual(self.client.get(pdf_url).status_code, 403)
                self.assertEqual(self.client.get(word_url).status_code, 403)
            with patch("web.rpt_2027_all_http._has_paid_access", return_value=True):
                catalogue = self.client.get("/api/rpt/2027/catalog").get_json()
                record = next(row for row in catalogue["subjects"] if row["code"] == CODE)
                self.assertEqual([row["year"] for row in record["years"]], [2])
                self.assertEqual(record["years"][0]["docx_url"], word_url)
                pdf = self.client.get(pdf_url)
                self.assertEqual(pdf.data, document_path(2).read_bytes())
                self.assertEqual(pdf.headers["X-RPT-Source-SHA256"], hashlib.sha256(pdf.data).hexdigest())
                self.assertEqual(pdf.headers["X-RPT-Personalization-Allowed"], "1")
                self.assertEqual(self.client.get(word_url).data, document_path(2, "docx").read_bytes())
                self.assertEqual(self.client.get(f"/api/rpt/2027/all/{CODE}/3.pdf").status_code, 404)

    def test_sjkc_catalog_and_download_require_paid_access_for_every_year(self):
        from rpt_2027.sjkc.bahasa_cina.documents import CODE, ROOT, YEARS, document_path

        folder = self.root / "sjkc" / "bahasa_cina"
        folder.mkdir(parents=True)
        for original in ROOT.glob("RPT_2027_Bahasa_Cina_SJKC_Tahun_*"):
            (folder / original.name).write_bytes(original.read_bytes())
        account = {"telegram_user_id": 42}
        with patch("web.rpt_2027_all_http._account", return_value=(account, None)):
            for paid in (False, True):
                with patch("web.rpt_2027_all_http._has_paid_access", return_value=paid):
                    data = self.client.get("/api/rpt/2027/catalog").get_json()
                    self.assertEqual(data["available_rpt"], 63)
                    self.assertEqual(len(expected_pairs()), 56)
                    entry = next(item for item in data["subjects"] if item["code"] == CODE)
                    self.assertEqual([year["year"] for year in entry["years"]], list(YEARS))
                    for meta in entry["years"]:
                        year = meta["year"]
                        self.assertEqual(meta["download_enabled"], paid)
                        self.assertEqual(meta["docx_ready"], paid)
                        pdf = self.client.get(f"/api/rpt/2027/all/{CODE}/{year}.pdf")
                        word = self.client.get(f"/api/rpt/2027/sjkc/bahasa-cina/{year}.docx")
                        self.assertEqual(pdf.status_code, 200 if paid else 403)
                        self.assertEqual(word.status_code, 200 if paid else 403)
                        if paid:
                            self.assertEqual(pdf.data, document_path(year).read_bytes())
                            self.assertEqual(word.data, document_path(year, "docx").read_bytes())
                            self.assertEqual(pdf.headers["X-RPT-Source-SHA256"],
                                             hashlib.sha256(pdf.data).hexdigest())
                            self.assertEqual(pdf.headers["X-RPT-Personalization-Allowed"], "1")
                            self.assertIn("attachment", word.headers["Content-Disposition"])
                            self.assertEqual(word.headers["Cache-Control"], "no-store, private")
                    if paid:
                        self.assertEqual(self.client.get(f"/api/rpt/2027/all/{CODE}/1.pdf").status_code, 404)
                        self.assertEqual(self.client.get("/api/rpt/2027/sjkc/bahasa-cina/2.zip").status_code, 404)

    def test_bm_sjk_catalog_paid_only_and_years_two_through_six(self):
        from rpt_2027.sjkc.bahasa_melayu.documents import CODE, document_path

        folder = self.root / "sjkc" / "bahasa_melayu"
        folder.mkdir(parents=True)
        years = (2, 3, 4, 5, 6)
        for year in years:
            for fmt in ("pdf", "docx"):
                original = document_path(year, fmt)
                (folder / original.name).write_bytes(original.read_bytes())
        with patch("web.rpt_2027_all_http._account", return_value=({"telegram_user_id": 42}, None)):
            with patch("web.rpt_2027_all_http._has_paid_access", return_value=False):
                for year in years:
                    self.assertEqual(self.client.get(f"/api/rpt/2027/sjkc/bahasa-melayu/{year}.docx").status_code, 403)
                    self.assertEqual(self.client.get(f"/api/rpt/2027/all/{CODE}/{year}.pdf").status_code, 403)
            with patch("web.rpt_2027_all_http._has_paid_access", return_value=True):
                data = self.client.get("/api/rpt/2027/catalog").get_json()
                self.assertEqual(data["available_rpt"], 63)
                bm = next(subject for subject in data["subjects"] if subject["code"] == CODE)
                self.assertEqual([item["year"] for item in bm["years"]], list(years))
                for item in bm["years"]:
                    year = item["year"]
                    self.assertEqual(item["docx_url"], f"/api/rpt/2027/sjkc/bahasa-melayu/{year}.docx")
                    with self.client.get(item["docx_url"]) as word:
                        self.assertEqual(word.data, document_path(year, "docx").read_bytes())
                    with self.client.get(f"/api/rpt/2027/all/{CODE}/{year}.pdf") as pdf:
                        self.assertEqual(pdf.data, document_path(year).read_bytes())
                        self.assertEqual(pdf.headers["X-RPT-Source-SHA256"], hashlib.sha256(pdf.data).hexdigest())
                self.assertEqual(self.client.get(f"/api/rpt/2027/all/{CODE}/7.pdf").status_code, 404)
                self.assertEqual(self.client.get("/api/rpt/2027/sjkc/bahasa-melayu/3.zip").status_code, 404)
                with self.client.get("/api/rpt/2027/all/bahasa_melayu/2.pdf") as old:
                    self.assertEqual(old.data, self.pdf)

    def test_sains_sjkc_catalog_and_downloads_are_paid_for_years_two_through_six(self):
        from rpt_2027.sjkc.sains.documents import CODE, document_path

        folder = self.root / "sjkc" / "sains"
        folder.mkdir(parents=True)
        for year in (2, 3, 4, 5, 6):
            for fmt in ("pdf", "docx"):
                original = document_path(year, fmt)
                (folder / original.name).write_bytes(original.read_bytes())
        word_url = "/api/rpt/2027/sjkc/sains/2.docx"
        pdf_url = f"/api/rpt/2027/all/{CODE}/2.pdf"
        with patch("web.rpt_2027_all_http._account", return_value=({"telegram_user_id": 42}, None)):
            with patch("web.rpt_2027_all_http._has_paid_access", return_value=False):
                self.assertEqual(self.client.get(word_url).status_code, 403)
                self.assertEqual(self.client.get(pdf_url).status_code, 403)
            with patch("web.rpt_2027_all_http._has_paid_access", return_value=True):
                subjects = self.client.get("/api/rpt/2027/catalog").get_json()["subjects"]
                sains = next(subject for subject in subjects if subject["code"] == CODE)
                self.assertEqual([item["year"] for item in sains["years"]], [2, 3, 4, 5, 6])
                for item in sains["years"]:
                    year = item["year"]
                    self.assertEqual(item["docx_url"], f"/api/rpt/2027/sjkc/sains/{year}.docx")
                    with self.client.get(item["docx_url"]) as word, self.client.get(f"/api/rpt/2027/all/{CODE}/{year}.pdf") as pdf:
                        self.assertEqual(word.data, document_path(year, "docx").read_bytes())
                        self.assertEqual(pdf.data, document_path(year).read_bytes())
                        self.assertEqual(pdf.headers["X-RPT-Source-SHA256"], hashlib.sha256(pdf.data).hexdigest())
                self.assertEqual(self.client.get(f"/api/rpt/2027/all/{CODE}/1.pdf").status_code, 404)

    def test_matematik_sjkc_has_separate_paid_word_and_pdf_for_years_two_and_three(self):
        from rpt_2027.sjkc.matematik.documents import CODE, document_path

        folder = self.root / "sjkc" / "matematik"
        folder.mkdir(parents=True)
        for year in (2, 3):
            for fmt in ("pdf", "docx"):
                source = document_path(year, fmt)
                (folder / source.name).write_bytes(source.read_bytes())

        with patch("web.rpt_2027_all_http._account", return_value=({"telegram_user_id": 42}, None)):
            for paid in (False, True):
                with patch("web.rpt_2027_all_http._has_paid_access", return_value=paid):
                    subjects = self.client.get("/api/rpt/2027/catalog").get_json()["subjects"]
                    maths = next(subject for subject in subjects if subject["code"] == CODE)
                    self.assertEqual([item["year"] for item in maths["years"]], [2, 3])
                    for item in maths["years"]:
                        year = item["year"]
                        word_url = f"/api/rpt/2027/sjkc/matematik/{year}.docx"
                        pdf_url = f"/api/rpt/2027/all/{CODE}/{year}.pdf"
                        self.assertEqual(item["download_enabled"], paid)
                        self.assertEqual(item["docx_url"], word_url if paid else None)
                        self.assertIn("Kumpulan A dan B", item["note"])
                        with self.client.get(word_url) as word, self.client.get(pdf_url) as pdf:
                            self.assertEqual(word.status_code, 200 if paid else 403)
                            self.assertEqual(pdf.status_code, 200 if paid else 403)
                            if paid:
                                self.assertEqual(word.data, document_path(year, "docx").read_bytes())
                                self.assertEqual(pdf.data, document_path(year).read_bytes())
                                self.assertEqual(pdf.headers["X-RPT-Source-SHA256"],
                                                 hashlib.sha256(pdf.data).hexdigest())
                    if paid:
                        self.assertEqual(self.client.get("/api/rpt/2027/sjkc/matematik/4.docx").status_code, 404)
                        with self.client.get("/api/rpt/2027/all/matematik/2.pdf") as sk:
                            self.assertEqual(sk.status_code, 200)
                            self.assertNotEqual(sk.data, document_path(2).read_bytes())

    def test_manifest_sha_tampering_blocks_only_corrupt_pdf(self):
        self.manifest["files"]["sains:6"]["sha256"]="0"*64
        self._save()
        data=catalog_data(root=self.root,allowed=True)
        self.assertEqual(data["available_rpt"],57)
        self.assertFalse(pdf_ready("sains",6,root=self.root))
        self.assertTrue(pdf_ready("sains",5,root=self.root))

    def test_incomplete_manifest_not_misrepresented_as_56_ready(self):
        del self.manifest["files"]["english:3"]
        self._save()
        self.assertEqual(catalog_data(root=self.root,allowed=True)["available_rpt"],len(math_sk.DIGESTS) + len(math_sk.DPK_DIGESTS))

    @patch("web.rpt_2027_all_http._account", return_value=({"telegram_user_id": 42}, None))
    def test_aligned_math_rpt_preserves_bytes_and_paid_cover_gate(self, _):
        for year, digest in math_sk.DIGESTS.items():
            path = math_sk.document_path(year, root=self.root / "matematik")
            self.assertEqual(pdf_path("matematik", year, root=self.root), path)
            url = f"/api/rpt/2027/all/matematik/{year}.pdf"
            for paid in (False, True):
                with patch("web.rpt_2027_all_http._has_paid_access", return_value=paid):
                    with self.client.get(url) as response:
                        self.assertEqual(response.data, path.read_bytes())
                        self.assertEqual(response.headers["X-RPT-Source-SHA256"], digest)
                        self.assertEqual(response.headers["X-RPT-Personalization-Allowed"], str(int(paid)))
            path.write_bytes(self.pdf)
            self.assertFalse(pdf_ready("matematik", year, root=self.root))
            self.assertEqual(self.client.get(url).status_code, 503)

    def test_paid_user_downloads_exact_pdf_no_trial_credit_change(self):
        paid={"telegram_user_id":42,"authenticated":True,"rakan_pembangun":True}
        with (patch("web.rpt_2027_all_http._account",return_value=(paid,None)),
              patch("web.rpt_2027_all_http._has_paid_access",return_value=True)):
            catalog=self.client.get("/api/rpt/2027/catalog")
            self.assertEqual(catalog.status_code,200)
            self.assertEqual(catalog.get_json()["available_rpt"],58)
            self.assertTrue(catalog.get_json()["personalization_allowed"])
            pdf=self.client.get("/api/rpt/2027/all/bahasa_arab/6.pdf")
            self.assertEqual(pdf.status_code,200)
            self.assertEqual(pdf.data,self.pdf)
            self.assertEqual(pdf.mimetype,"application/pdf")
            self.assertEqual(pdf.headers["X-RPT-Source-SHA256"],
                             hashlib.sha256(self.pdf).hexdigest())
            self.assertIn("attachment",pdf.headers["Content-Disposition"])
            self.assertEqual(pdf.headers["Cache-Control"],"no-store, private")
            self.assertEqual(pdf.headers["X-RPT-Personalization-Allowed"],"1")

    def test_unpaid_user_downloads_unmodified_pdf_without_paid_cover(self):
        trial={"telegram_user_id":42,"authenticated":True,"free_remaining":10}
        with (patch("web.rpt_2027_all_http._account",return_value=(trial,None)),
              patch("web.rpt_2027_all_http._has_paid_access",return_value=False)):
            catalog=self.client.get("/api/rpt/2027/catalog")
            self.assertEqual(catalog.status_code,200)
            self.assertEqual(catalog.get_json()["available_rpt"],58)
            self.assertTrue(catalog.get_json()["allowed"])
            self.assertFalse(catalog.get_json()["personalization_allowed"])
            result=self.client.get("/api/rpt/2027/all/english/2.pdf")
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.data,self.pdf)
            self.assertEqual(result.headers["X-RPT-Personalization-Allowed"],"0")

    def test_unauthenticated_blocked_and_invalid_year_404(self):
        from flask import jsonify
        with patch("web.rpt_2027_all_http._account",
                   side_effect=lambda:(None,(jsonify({"error":"Login required"}),401))):
            self.assertEqual(self.client.get("/api/rpt/2027/catalog").status_code,401)
            self.assertEqual(self.client.get("/api/rpt/2027/all/english/2.pdf").status_code,401)
            self.assertEqual(self.client.get("/api/rpt/2027/sjkc/bahasa-cina/2.docx").status_code,401)
        with (patch("web.rpt_2027_all_http._account",return_value=({"telegram_user_id":42},None)),
              patch("web.rpt_2027_all_http._has_paid_access",return_value=True)):
            self.assertEqual(self.client.get("/api/rpt/2027/all/rbt/2.pdf").status_code,404)
            self.assertEqual(self.client.get("/api/rpt/2027/all/sains/1.pdf").status_code,404)
            self.assertEqual(self.client.get("/api/rpt/2027/all/english/1.pdf").status_code,404)
            self.assertEqual(self.client.get("/api/rpt/2027/all/../../etc/passwd").status_code,404)

if __name__=="__main__":
    unittest.main()
