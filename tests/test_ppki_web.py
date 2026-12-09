"""PPKI-only Web catalog, authenticated downloads and shared trial access."""
from hashlib import sha256
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.run_web_v1_preview import app
from web import native_telegram_ppki_client as ppki


class PpkiWebTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.source_requests = []
        self.paid = True
        self.credits = 1
        self.selection = {"year": 2, "subject": ppki.SUBJECT, "unit": ppki.UNIT, "lesson": "014"}
        self.catalog = {
            "source": ppki.SOURCE, "year": 2,
            "subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}],
            "components": [{"value": ppki.COMPONENT, "label": "Pengurusan Diri"}],
            "units": [{"value": ppki.UNIT, "label": "Unit 2 · Diri Bersih Badan Sihat"}],
            "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}", "formats": ["word", "pdf"],
                         "textbook_ref": "Buku Teks hlm. 21"} for n in range(1, 15)],
        }
        self.catalog_year3 = None
        self.catalog_year4 = None
        self.catalog_year5 = None
        self.catalog_year6 = None
        self.pdf = b"%PDF-1.4\n" + b"%" * 9000
        self.docx = BytesIO()
        with ZipFile(self.docx, "w") as doc:
            doc.writestr("word/document.xml", "<w:document/>")
        auth_config = {"CIKGULAJU_WEB_SESSION_SECRET": "x" * 40}
        for substitute in (
            patch("web_v1_telegram_auth_routes._config", return_value=auth_config),
            patch("web_v1_sessions.verify_session_ticket", return_value=42),
            patch("web_v1_telegram_auth_routes._lookup", side_effect=self._account_lookup),
            patch("web.unified_rph_web._account", side_effect=lambda: (self._account_lookup(), None)),
            patch("web.rpt_2027_all_http._account", side_effect=lambda: (self._account_lookup(), None)),
            patch("web.unified_rph_web._has_paid_access", side_effect=lambda _: self.paid),
            patch("web.rpt_2027_all_http._has_paid_access", side_effect=lambda _: self.paid),
            patch.object(ppki, "_request", side_effect=self._request),
        ):
            substitute.start()
            self.addCleanup(substitute.stop)

    def _account_lookup(self, *_):
        return {"telegram_user_id": 42, "free_remaining": self.credits}

    def _request(self, path, mime, limit, payload=None):
        self.source_requests.append((path, payload))
        if path in ("subject-catalog?year=2&subject=" + ppki.ENGLISH_SUBJECT,
                    "subject-catalog?year=2&subject=" + ppki.MALAY_SUBJECT):
            raise ppki.NativeRPHUnavailable("English source not deployed in legacy fixture")
        if path == "catalog":
            return json.dumps(self.catalog).encode()
        if path == "catalog?year=3":
            if self.catalog_year3 is None:
                raise ppki.NativeRPHUnavailable("Year 3 source is not deployed")
            return json.dumps(self.catalog_year3).encode()
        if path == "catalog?year=4":
            if self.catalog_year4 is None:
                raise ppki.NativeRPHUnavailable("Year 4 source is not deployed")
            return json.dumps(self.catalog_year4).encode()
        if path == "catalog?year=5":
            if self.catalog_year5 is None:
                raise ppki.NativeRPHUnavailable("Year 5 source is not deployed")
            return json.dumps(self.catalog_year5).encode()
        if path == "catalog?year=6":
            if self.catalog_year6 is None:
                raise ppki.NativeRPHUnavailable("Year 6 source is not deployed")
            return json.dumps(self.catalog_year6).encode()
        if path in ("rpt.pdf?year=6", "rpt-manipulatif.pdf?year=6", "rpt.pdf?year=5", "rpt-manipulatif.pdf?year=5", "rpt-manipulatif.pdf?year=4", "rpt.pdf?year=4", "rpt.pdf", "rpt-current.pdf", "rpt-manipulatif.pdf", "rpt.pdf?year=3", "rpt-manipulatif.pdf?year=3"):
            return self.pdf
        return self.docx.getvalue() if payload["format"] == "word" else self.pdf

    def test_separate_menu_path(self):
        opts = "/api/options"
        queries = [
            ({"kind": "subjects", "curriculum": "ppki"}, ppki.SUBJECT),
            ({"kind": "components", "subject": ppki.SUBJECT}, ppki.COMPONENT),
            ({"kind": "units", "subject": ppki.SUBJECT, "component": ppki.COMPONENT}, ppki.UNIT),
            ({"kind": "pdp", "subject": ppki.SUBJECT, "unit": ppki.UNIT}, "001"),
        ]
        for query, token in queries:
            response = self.client.get(opts, query_string={"year": 2, **query})
            self.assertEqual(response.status_code, 200, response.get_json())
            self.assertEqual(response.get_json()[0]["value"], token)
        self.assertEqual(len(response.get_json()), 14)
        self.assertEqual(self.client.get(opts, query_string={"year": 3, **queries[0][0]}).status_code, 503)
        self.assertEqual(self.client.get(opts, query_string={"year": 4, **queries[0][0]}).status_code, 503)
        self.assertEqual(self.client.get(opts, query_string={"year": 2, "kind": "pdp", "subject": ppki.SUBJECT,
                                                             "unit": "u01"}).status_code, 400)

    def test_year2_media_match_exact_lessons(self):
        def unit_record(unit, numbers):
            return {
                "value": unit, "label": unit,
                "lessons": [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                             "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                            for number in numbers],
            }

        self.catalog["additional_units"] = [unit_record(ppki.UNIT3, ppki.UNIT_LESSONS[ppki.UNIT3])]
        self.catalog["kemahiran_manipulatif"] = [
            unit_record(unit, numbers) for unit, numbers in ppki.MANIPULATIVE_UNIT_LESSONS.items()
        ]
        path = "/api/web/rph/extra-materials"
        rasa = {**self.selection, "unit": ppki.UNIT3, "lesson": "015"}
        self.paid = False
        for number in range(15, 19):
            response = self.client.get(path, query_string={**rasa, "lesson": f"{number:03d}"})
            self.assertEqual(response.status_code, 200)
            record, = response.json["items"]
            self.assertEqual((record["type"], record["action"]), ("audio", "Muat Turun Audio"))
            self.assertIn("id=19tKkCMYNtEd49dGOtnnA3338vQXRtY4C", record["url"])
        for unit, number, action, source in (
            (ppki.MANIPULATIVE_UNIT1, "050", "Dengar Audio", "riamusicstore.com/product/sayang-kinabalu/"),
            (ppki.MANIPULATIVE_UNIT2, "055", "Mainkan Rakaman", "youtube.com/watch?v=afPw9Bry2rA"),
        ):
            response = self.client.get(path, query_string={**rasa, "unit": unit, "lesson": number})
            record, = response.json["items"]
            self.assertEqual(record["action"], action)
            self.assertIn(source, record["url"])
        sounds = {**rasa, "unit": ppki.MANIPULATIVE_UNIT3, "lesson": "064"}
        plane = "1Ig0seAVuGqHJhLwRjoZrL8tYEKM40gJK"
        birds = "1HlKNJhtrp5ASu5NDaby9GUhMO9PnfWez"
        bell = "1d-vr96Ik_Jr6PttY2h7pou1wqeGNa92A"
        for number, file_ids in (("064", (plane, birds, bell)), ("065", (bell,)),
                                 ("066", (plane, birds, bell))):
            response = self.client.get(path, query_string={**sounds, "lesson": number})
            self.assertEqual(response.status_code, 200)
            for record, file_id in zip(response.json["items"], file_ids, strict=True):
                self.assertEqual((record["type"], record["action"]), ("audio", "Muat Turun Audio"))
                self.assertEqual(record["url"], "https://drive.usercontent.google.com/download?"
                                 f"id={file_id}&export=download&confirm=t")
        for wrong in (self.selection, {**rasa, "unit": ppki.UNIT4}, {**sounds, "lesson": "067"},
                      {**rasa, "unit": ppki.MANIPULATIVE_UNIT1, "lesson": "051"}):
            self.assertEqual(self.client.get(path, query_string=wrong).json["items"], [])
        self.assertTrue(all(request == ("catalog", None) for request in self.source_requests))
        self.credits = 0
        self.assertEqual(self.client.get(path, query_string=rasa).status_code, 403)
        self.assertEqual(self.client.get(path, query_string=sounds).status_code, 403)

    def test_year3_exact_pdp_rph_and_rpt_access(self):
        self.catalog_year3 = {
            **self.catalog, "year": 3,
            "units": [{"value": ppki.UNIT1, "label": "Unit 1 · Sekolah, Duniaku"}],
            "lessons": [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks hlm. 4–16"}
                        for number in range(1, 18)],
        }
        selection = {**self.selection, "year": 3, "unit": ppki.UNIT1, "lesson": "017"}
        choices = self.client.get("/api/options", query_string={
            "year": 3, "kind": "pdp", "subject": ppki.SUBJECT, "unit": ppki.UNIT1,
        })
        self.assertEqual([row["value"] for row in choices.json], [f"{number:03d}" for number in range(1, 18)])
        for fmt in ("word", "pdf"):
            response = self.client.get(f"/api/web/rph/{fmt}", query_string=selection)
            self.assertEqual(response.status_code, 200)
            self.assertIn("TAHUN_3_017", response.headers["Content-Disposition"])
            self.assertEqual(self.source_requests[-1][1]["selection"], selection)
        self.assertEqual(self.client.get("/api/web/rph/availability",
                         query_string={**selection, "year": 2}).status_code, 503)
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_CODE]
        self.assertEqual([item["year"] for item in entry["years"]], [2, 3])
        self.assertIn("17 PdP Unit 1", entry["years"][1]["note"])
        url = f"/api/rpt/2027/all/{ppki.RPT_CODE}/3.pdf"
        rpt = self.client.get(url)
        self.assertEqual(rpt.status_code, 200)
        self.assertIn("TAHUN_3_UNIT_1", rpt.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt.pdf?year=3")
        materials = "/api/web/rph/extra-materials"
        self.assertEqual(self.client.get(materials, query_string=selection).json["items"], [])
        media = self.client.get(materials, query_string={**selection, "lesson": "003"}).json
        self.assertEqual(media["status"], "SUMBER_ASAL")
        video, audio = media["items"]
        self.assertEqual((video["type"], video["action"]), ("video", "Muat Turun Video"))
        self.assertEqual((audio["type"], audio["action"]), ("audio", "Muat Turun Audio"))
        self.assertIn("id=1oU6Nvp2LpwkI-zgBCZFgM7mkcwUV2q_u", video["url"])
        self.assertIn("id=1uQtgQqy2mSFBRjENMi_NXmZc3M6T9x7b", audio["url"])
        for item in (video, audio):
            self.assertTrue(item["url"].startswith("https://drive.usercontent.google.com/download?"))
        self.paid = False
        self.assertEqual(self.client.get(url).status_code, 403)
        self.credits = 0
        blocked = self.client.get(materials, query_string={**selection, "lesson": "003"})
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json["code"], "FREE_TRIAL_EXHAUSTED")

        self.paid = True
        self.catalog_year3["additional_units"] = [{
            "value": unit, "label": label,
            "lessons": [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                        for number in numbers],
        } for unit, label, numbers in (
            (ppki.UNIT, "Unit 2", range(18, 36)),
            (ppki.UNIT3, "Unit 3", range(36, 40)),
        )]
        selection = {**selection, "unit": ppki.UNIT3, "lesson": "039"}
        self.assertEqual(self.client.get("/api/web/rph/pdf", query_string=selection).status_code, 200)
        self.assertEqual(self.client.get(materials, query_string=selection).json["items"], [])
        can_mali_can = self.client.get(materials, query_string={**selection, "lesson": "036"}).json
        audio, video = can_mali_can["items"]
        self.assertEqual((audio["type"], audio["action"]), ("audio", "Dengar Audio"))
        self.assertTrue(audio["url"].endswith("Chan-Mali-Chan-Flexi5-Sample-Sound.mp3"))
        self.assertEqual((video["type"], video["action"]), ("video", "Mainkan Rakaman"))
        self.assertTrue(video["url"].endswith("HmPxwUhtehs"))
        self.assertEqual(self.client.get("/api/web/rph/availability",
            query_string={**selection, "unit": ppki.UNIT}).status_code, 503)
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_CODE]
        self.assertIn("39 PdP Unit 1–3", entry["years"][1]["note"])
        self.assertIn("TAHUN_3_UNIT_1_2_3_2027.pdf", self.client.get(url).headers["Content-Disposition"])

        for unit, first, last in ((ppki.UNIT4, 40, 43), (ppki.UNIT5, 44, 49)):
            self.catalog_year3["additional_units"].append({
                "value": unit, "label": f"Unit {unit[1:3]}",
                "lessons": [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                             "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                            for number in range(first, last + 1)],
            })
            selection = {**selection, "unit": unit, "lesson": f"{last:03d}"}
            self.assertEqual(self.client.get("/api/web/rph/word", query_string=selection).status_code, 200)
            self.assertEqual(self.client.get(materials, query_string=selection).json["items"], [])
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_CODE]
        self.assertIn("49 PdP Unit 1–5", entry["years"][1]["note"])
        self.assertIn("TAHUN_3_UNIT_1_2_3_4_5_2027.pdf", self.client.get(url).headers["Content-Disposition"])


    def test_year4_catalog_works_during_progressive_publication(self):
        self.catalog_year4 = {
            **self.catalog, "year": 4,
            "units": [{"value": ppki.UNIT1, "label": "Unit 1 · Bertamu di Inap Desa"}],
            "lessons": [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                        for number in range(1, 10)],
        }
        selected = {"year": 4, "subject": ppki.SUBJECT, "unit": ppki.UNIT1, "lesson": "009"}
        opts = self.client.get("/api/options", query_string={
            "year": 4, "kind": "pdp", "subject": ppki.SUBJECT, "unit": ppki.UNIT1,
        })
        self.assertEqual([row["value"] for row in opts.json], [f"{n:03d}" for n in range(1, 10)])
        self.assertEqual(self.client.get("/api/web/rph/word", query_string=selected).status_code, 200)
        self.assertEqual(self.client.get("/api/web/rph/availability",
                         query_string={**selected, "lesson": "010"}).status_code, 503)
        rpt = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/4.pdf")
        self.assertEqual(rpt.status_code, 200)
        self.assertIn("TAHUN_4_UNIT_1", rpt.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt.pdf?year=4")
        self.assertEqual(self.client.get(f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/4.pdf").status_code, 404)
        self.catalog_year4["additional_units"] = [{
            "value": ppki.UNIT, "label": "Unit 2 · Kebersihan Diri",
            "lessons": [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                        for number in range(10, 26)],
        }]
        query = {"year": 4, "kind": "pdp", "subject": ppki.SUBJECT, "unit": ppki.UNIT}
        opts = self.client.get("/api/options", query_string=query)
        self.assertEqual([row["value"] for row in opts.json], [f"{n:03d}" for n in range(10, 26)])
        for fmt in ("word", "pdf"):
            choice = {**selected, "unit": ppki.UNIT, "lesson": "025"}
            self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=choice).status_code, 200)
        rpt = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/4.pdf")
        self.assertIn("TAHUN_4_UNIT_1_2_2027.pdf", rpt.headers["Content-Disposition"])
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_CODE]
        year4, = [row for row in entry["years"] if row["year"] == 4]
        self.assertIn("25 PdP Unit 1–2", year4["note"])

        for unit, label, numbers in (
            (ppki.UNIT3, "Unit 3 · Perasaanku", range(26, 34)),
            (ppki.UNIT4, "Unit 4 · Budayakan Amalan Murni", range(34, 40)),
        ):
            expected = [f"{n:03d}" for n in numbers]
            self.catalog_year4["additional_units"].append({
                "value": unit, "label": label,
                "lessons": [{"value": n, "label": f"PdP {n}", "formats": ["word", "pdf"],
                             "textbook_ref": "Buku Teks"} for n in expected],
            })
            opts = self.client.get("/api/options", query_string={**query, "unit": unit})
            self.assertEqual([row["value"] for row in opts.json], expected)
            for fmt in ("word", "pdf"):
                choice = {**selected, "unit": unit, "lesson": expected[-1]}
                self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=choice).status_code, 200)
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_CODE]
        year4, = [row for row in entry["years"] if row["year"] == 4]
        self.assertIn("39 PdP Unit 1–4", year4["note"])
        rpt = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/4.pdf")
        self.assertIn("TAHUN_4_UNIT_1_2_3_4_2027.pdf", rpt.headers["Content-Disposition"])


    def test_year5_six_pengurusan_diri_units_and_rpt(self):
        def rows(numbers):
            return [{"value": f"{n:03d}", "label": f"PdP {n:03d}",
                     "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                    for n in numbers]

        units = (
            (ppki.UNIT1, range(1, 10)), (ppki.UNIT, range(10, 14)), (ppki.UNIT3, range(14, 22)),
            (ppki.UNIT4, range(22, 30)), (ppki.UNIT5, range(30, 34)), (ppki.UNIT6, range(34, 42)),
        )
        self.catalog_year5 = {
            **self.catalog, "year": 5, "units": [{"value": ppki.UNIT1, "label": "Kesusilaan Cerminan Diri"}],
            "lessons": rows(units[0][1]), "additional_units": [
                {"value": unit, "label": unit, "lessons": rows(numbers)}
                for unit, numbers in units[1:]
            ],
        }
        opts = self.client.get("/api/options", query_string={
            "year": 5, "kind": "units", "subject": ppki.SUBJECT, "component": ppki.COMPONENT,
        })
        self.assertEqual([x["value"] for x in opts.json], [key for key, _ in units])
        for unit, numbers in units:
            query = {"year": 5, "subject": ppki.SUBJECT, "unit": unit}
            opts = self.client.get("/api/options", query_string={**query, "kind": "pdp"})
            self.assertEqual([row["value"] for row in opts.json], [f"{n:03d}" for n in numbers])
            selection = {**query, "lesson": f"{numbers[-1]:03d}"}
            for fmt in ("word", "pdf"):
                self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=selection).status_code, 200)
        path = f"/api/rpt/2027/all/{ppki.RPT_CODE}/5.pdf"
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("TAHUN_5_UNIT_1_2_3_4_5_6_2027.pdf", response.headers["Content-Disposition"])
        self.assertEqual(self.client.get(f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/5.pdf").status_code, 404)
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_CODE]
        year5, = [row for row in entry["years"] if row["year"] == 5]
        self.assertIn("41 PdP Unit 1–6", year5["note"])
        self.catalog_year5["kemahiran_manipulatif"] = [{
            "value": unit, "label": unit, "lessons": rows(numbers),
        } for unit, numbers in (
            (ppki.MANIPULATIVE_UNIT1, range(42, 62)),
            (ppki.MANIPULATIVE_UNIT2, range(62, 75)),
            (ppki.MANIPULATIVE_UNIT3, range(75, 85)),
        )]
        units = self.client.get("/api/options", query_string={
            "year": 5, "kind": "units", "subject": ppki.SUBJECT, "component": ppki.MANIPULATIVE_COMPONENT,
        })
        self.assertEqual([unit["value"] for unit in units.json], [
            ppki.MANIPULATIVE_UNIT1, ppki.MANIPULATIVE_UNIT2, ppki.MANIPULATIVE_UNIT3,
        ])
        query = {"year": 5, "subject": ppki.SUBJECT, "unit": ppki.MANIPULATIVE_UNIT2, "lesson": "070"}
        for fmt in ("word", "pdf"):
            self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=query).status_code, 200)
        materials = "/api/web/rph/extra-materials"
        audio = self.client.get(materials, query_string=query).json["items"]
        self.assertEqual(len(audio), 3)
        self.assertTrue(all(item["action"] == "Muat Turun Audio" for item in audio))
        self.assertEqual(len({item["url"] for item in audio}), 3)
        self.assertEqual(self.client.get(materials, query_string={**query, "lesson": "071"}).json["items"], [])
        self.assertEqual(self.client.get(materials, query_string={**query, "unit": ppki.MANIPULATIVE_UNIT1}).json["items"], [])
        for number in ("046", "047", "048", "049"):
            media = self.client.get(materials, query_string={
                **query, "unit": ppki.MANIPULATIVE_UNIT1, "lesson": number,
            }).json["items"]
            self.assertTrue(any(item["type"] == "audio" and item["action"] == "Dengar Audio" for item in media))
        km_path = f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/5.pdf"
        result = self.client.get(km_path)
        self.assertIn(ppki.RPT_MANIPULATIVE_YEAR5_FILENAME, result.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt-manipulatif.pdf?year=5")
        listing = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in listing["subjects"] if row["code"] == ppki.RPT_MANIPULATIVE_CODE]
        year5, = [row for row in entry["years"] if row["year"] == 5]
        self.assertIn("43 PdP Unit 1–3", year5["note"])
        self.paid = False
        self.credits = 0
        self.assertEqual(self.client.get(km_path).status_code, 403)
        self.assertEqual(self.client.get(materials, query_string=query).status_code, 403)
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_year6_components_documents_and_agency_videos(self):
        def rows(numbers):
            return [{"value": f"{n:03d}", "label": f"PdP {n:03d}",
                     "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                    for n in numbers]

        units = (
            (ppki.UNIT1, range(1, 9)), (ppki.UNIT, range(9, 16)), (ppki.UNIT3, range(16, 20)),
            (ppki.UNIT4, range(20, 24)), (ppki.UNIT5, range(24, 28)), (ppki.UNIT6, range(28, 36)),
        )
        self.catalog_year6 = {
            **self.catalog, "year": 6, "units": [{"value": ppki.UNIT1, "label": "Wira Tidak Didendang"}],
            "lessons": rows(units[0][1]), "additional_units": [
                {"value": unit, "label": unit, "lessons": rows(numbers)}
                for unit, numbers in units[1:]
            ],
        }
        base_query = {"year": 6, "subject": ppki.SUBJECT}
        option = self.client.get("/api/options", query_string={**base_query, "kind": "components"})
        self.assertEqual([item["value"] for item in option.json], [ppki.COMPONENT])
        for unit, numbers in units:
            options = self.client.get("/api/options", query_string={**base_query, "kind": "pdp", "unit": unit})
            self.assertEqual([row["value"] for row in options.json], [f"{n:03d}" for n in numbers])
            query = {**base_query, "unit": unit, "lesson": f"{numbers[-1]:03d}"}
            for fmt in ppki.FORMATS:
                self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=query).status_code, 200)
        media = "/api/web/rph/extra-materials"
        selected = {**base_query, "unit": ppki.UNIT1, "lesson": "002"}
        items = self.client.get(media, query_string=selected).json["items"]
        self.assertEqual(len(items), 4)
        self.assertTrue(all(item["action"] == "Mainkan Rakaman" for item in items))
        self.assertEqual(self.client.get(media, query_string={**selected, "lesson": "003"}).json["items"], [])
        path = f"/api/rpt/2027/all/{ppki.RPT_CODE}/6.pdf"
        rpt = self.client.get(path)
        self.assertEqual(rpt.status_code, 200)
        self.assertIn("TAHUN_6_UNIT_1_2_3_4_5_6_2027.pdf", rpt.headers["Content-Disposition"])
        km_path = f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/6.pdf"
        self.assertEqual(self.client.get(km_path).status_code, 404)
        km_units = (
            (ppki.MANIPULATIVE_UNIT1, range(36, 54)),
            (ppki.MANIPULATIVE_UNIT2, range(54, 64)),
            (ppki.MANIPULATIVE_UNIT3, range(64, 70)),
        )
        self.catalog_year6["kemahiran_manipulatif"] = [{
            "value": unit, "label": unit, "lessons": rows(numbers),
        } for unit, numbers in km_units]
        comp = self.client.get("/api/options", query_string={**base_query, "kind": "components"})
        self.assertEqual([item["value"] for item in comp.json], [ppki.COMPONENT, ppki.MANIPULATIVE_COMPONENT])
        for unit, numbers in km_units:
            options = self.client.get("/api/options", query_string={**base_query, "kind": "pdp", "unit": unit})
            self.assertEqual([row["value"] for row in options.json], [f"{n:03d}" for n in numbers])
            choice = {**base_query, "unit": unit, "lesson": f"{numbers[-1]:03d}"}
            for fmt in ppki.FORMATS:
                self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=choice).status_code, 200)
        for number in ("040", "041", "042"):
            choice = {**base_query, "unit": ppki.MANIPULATIVE_UNIT1, "lesson": number}
            clips = self.client.get(media, query_string=choice).json["items"]
            self.assertEqual(len(clips), 2)
            self.assertTrue(all(item["action"] == "Mainkan Rakaman" for item in clips))
        self.assertEqual(self.client.get(media, query_string={**choice, "lesson": "043"}).json["items"], [])
        tempo = {**base_query, "unit": ppki.MANIPULATIVE_UNIT3, "lesson": "066"}
        clip, = self.client.get(media, query_string=tempo).json["items"]
        self.assertEqual((clip["type"], clip["action"]), ("audio", "Muat Turun Audio"))
        self.assertIn("id=1DOe-RuYGUKyaoymT_8BgMCfsYZBN5fj-", clip["url"])
        self.assertIn("80 dan 100 BPM", clip["title"])
        for other in ({**tempo, "lesson": "065"}, {**tempo, "unit": ppki.MANIPULATIVE_UNIT2}):
            self.assertEqual(self.client.get(media, query_string=other).json["items"], [])
        km_rpt = self.client.get(km_path)
        self.assertEqual(km_rpt.status_code, 200)
        self.assertIn(ppki.RPT_MANIPULATIVE_YEAR6_FILENAME, km_rpt.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt-manipulatif.pdf?year=6")
        self.paid = False
        self.assertEqual(self.client.get(km_path).status_code, 403)
        self.credits = 0
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.get(media, query_string=selected).status_code, 403)
        self.assertEqual(self.client.get(media, query_string=tempo).status_code, 403)

    def test_year4_manipulative_rph_rpt_and_media(self):
        def lessons(numbers):
            return [{"value": f"{number:03d}", "label": f"PdP {number:03d}",
                     "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                    for number in numbers]

        self.catalog_year4 = {
            **self.catalog, "year": 4, "units": [{"value": ppki.UNIT1, "label": "Bertamu di Inap Desa"}],
            "lessons": lessons(range(1, 10)),
            "additional_units": [
                {"value": unit, "label": unit, "lessons": lessons(numbers)}
                for unit, numbers in ((ppki.UNIT, range(10, 26)), (ppki.UNIT3, range(26, 34)),
                                      (ppki.UNIT4, range(34, 40)))
            ],
        }
        materials = "/api/web/rph/extra-materials"
        selected = {"year": 4, "subject": ppki.SUBJECT, "unit": ppki.MANIPULATIVE_UNIT1, "lesson": "043"}
        self.assertEqual(self.client.get(materials, query_string=selected).json["items"], [])
        self.catalog_year4["kemahiran_manipulatif"] = [
            {"value": unit, "label": unit, "lessons": lessons(numbers)}
            for unit, numbers in (
                (ppki.MANIPULATIVE_UNIT1, range(40, 55)), (ppki.MANIPULATIVE_UNIT2, range(55, 67)),
                (ppki.MANIPULATIVE_UNIT3, range(67, 79)),
            )
        ]
        r = self.client.get("/api/options", query_string={
            "kind": "units", "year": 4, "subject": ppki.SUBJECT, "component": ppki.MANIPULATIVE_COMPONENT,
        })
        self.assertEqual(len(r.json), 3)
        for fmt in ("word", "pdf"):
            r = self.client.get(f"/api/web/rph/{fmt}", query_string=selected)
            self.assertEqual(r.status_code, 200)
            self.assertIn("TAHUN_4_043", r.headers["Content-Disposition"])

        for unit, token, video in (
            (ppki.MANIPULATIVE_UNIT1, "043", "QKYC5Eaz0d0"),
            (ppki.MANIPULATIVE_UNIT1, "044", "QKYC5Eaz0d0"),
            (ppki.MANIPULATIVE_UNIT1, "045", "QKYC5Eaz0d0"),
            (ppki.MANIPULATIVE_UNIT2, "066", "w8nwZiAxkuE"),
        ):
            r = self.client.get(materials, query_string={**selected, "unit": unit, "lesson": token})
            item, = r.json["items"]
            self.assertEqual(r.json["status"], "PAUTAN_RAKAMAN")
            self.assertEqual((item["type"], item["action"]), ("video", "Mainkan Rakaman"))
            self.assertEqual(item["url"], "https://www.youtube.com/watch?v=" + video)
        self.assertEqual(self.client.get(materials, query_string={**selected, "lesson": "046"}).json["items"], [])
        self.assertEqual(self.client.get(materials, query_string={**selected, "unit": ppki.UNIT}).json["items"], [])
        path = f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/4.pdf"
        r = self.client.get(path)
        self.assertEqual(r.status_code, 200)
        self.assertIn(ppki.RPT_MANIPULATIVE_YEAR4_FILENAME, r.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt-manipulatif.pdf?year=4")
        self.paid = False
        self.credits = 0
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.get(materials, query_string=selected).status_code, 403)

    def test_year3_manipulative_rph_and_rpt(self):
        self.catalog_year3 = {
            **self.catalog, "year": 3,
            "units": [{"value": ppki.UNIT1, "label": "Unit 1 · Sekolah, Duniaku"}],
            "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                        for n in range(1, 18)],
        }
        rpt = f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/3.pdf"
        self.assertEqual(self.client.get(rpt).status_code, 404)
        self.catalog_year3["kemahiran_manipulatif"] = [{
            "value": unit, "label": unit,
            "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                        for n in numbers],
        } for unit, numbers in ppki.YEAR3_MANIPULATIVE_UNIT_LESSONS.items()]
        selected = {"year": 3, "subject": ppki.SUBJECT, "unit": ppki.MANIPULATIVE_UNIT3, "lesson": "073"}
        self.assertEqual(self.client.get("/api/web/rph/word", query_string=selected).status_code, 200)
        self.assertEqual(self.client.get("/api/web/rph/availability",
                         query_string={**selected, "lesson": "064", "unit": ppki.UNIT1}).status_code, 503)
        data = self.client.get("/api/rpt/2027/catalog").json
        entry, = [row for row in data["subjects"] if row["code"] == ppki.RPT_MANIPULATIVE_CODE]
        self.assertEqual(entry["years"][0]["year"], 3)
        self.assertIn("24 PdP Unit 1–3", entry["years"][0]["note"])
        result = self.client.get(rpt)
        self.assertEqual(result.status_code, 200)
        self.assertIn("KEMAHIRAN_MANIPULATIF_TAHUN_3", result.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt-manipulatif.pdf?year=3")
        media = "/api/web/rph/extra-materials"
        situations = (
            "1PE_jh74ozM0dFQP7pgog0jKBCBxGSl5s",
            "1ciXKlkIhdD_0PcszWGIgRCDi6t9RqsDc",
            "1d-vr96Ik_Jr6PttY2h7pou1wqeGNa92A",
            "1Ig0seAVuGqHJhLwRjoZrL8tYEKM40gJK",
        )
        for number, ids in (
            ("062", ("1ssu077B9Tm2ItgGvSYvAZLJXjlakdWjb",)),
            ("063", (*situations, "1HlKNJhtrp5ASu5NDaby9GUhMO9PnfWez")),
            ("064", situations),
        ):
            response = self.client.get(media, query_string={**selected, "lesson": number})
            self.assertEqual(response.status_code, 200)
            for item, file_id in zip(response.json["items"], ids, strict=True):
                self.assertEqual((item["type"], item["action"]), ("audio", "Muat Turun Audio"))
                self.assertEqual(item["url"], "https://drive.usercontent.google.com/download?"
                                 f"id={file_id}&export=download&confirm=t")
        self.assertEqual(self.client.get(media, query_string={**selected, "lesson": "065"}).json["items"], [])
        self.paid = False
        self.assertEqual(self.client.get(rpt).status_code, 403)
        self.credits = 0
        self.assertEqual(self.client.get(media, query_string={**selected, "lesson": "063"}).status_code, 403)

    def test_manipulative_component_selection_and_existing_rpt(self):
        opts = "/api/options"
        query = {"year": 2, "subject": ppki.SUBJECT}
        self.assertEqual(self.client.get(opts, query_string={**query, "kind": "components"}).json,
                         self.catalog["components"])
        self.catalog["kemahiran_manipulatif"] = [{
            "value": ppki.MANIPULATIVE_UNIT1, "label": "Unit 1 · Kami Aktif",
            "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}",
                         "formats": ["word", "pdf"], "textbook_ref": "Buku Teks hlm. 39"}
                        for n in range(40, 44)],
        }]
        self.assertEqual([row["value"] for row in self.client.get(
            opts, query_string={**query, "kind": "components"}).json],
            [ppki.COMPONENT, ppki.MANIPULATIVE_COMPONENT])
        self.assertEqual([row["value"] for row in self.client.get(
            opts, query_string={**query, "kind": "units", "component": ppki.MANIPULATIVE_COMPONENT}).json],
            [ppki.MANIPULATIVE_UNIT1])
        self.assertEqual([row["value"] for row in self.client.get(
            opts, query_string={**query, "kind": "pdp", "unit": ppki.MANIPULATIVE_UNIT1}).json],
            ["040", "041", "042", "043"])
        selected = {**query, "unit": ppki.MANIPULATIVE_UNIT1, "lesson": "040"}
        self.assertEqual(self.client.get("/api/web/rph/word", query_string=selected).status_code, 200)
        self.assertEqual(self.client.get("/api/web/rph/pdf", query_string=selected).status_code, 200)
        self.assertGreaterEqual(self.client.get("/api/web/rph/word", query_string={
            **selected, "unit": ppki.UNIT}).status_code, 400)
        entry, = [row for row in self.client.get("/api/rpt/2027/catalog").json["subjects"]
                  if row["code"] == ppki.RPT_CODE]
        self.assertIn("Pengurusan Diri · Agihan 14 PdP Unit 2", entry["years"][0]["note"])

    def test_complete_manipulative_catalog_and_paid_rpt(self):
        labels = ("Kami Aktif", "Jari Kreatif", "Lihat, Dengar dan Rasa")
        self.catalog["kemahiran_manipulatif"] = [
            {"value": unit_id, "label": label, "lessons": [
                {"value": f"{number:03d}", "label": f"PdP {number:03d}",
                 "formats": ["word", "pdf"], "textbook_ref": "Buku Teks"}
                for number in numbers]}
            for (unit_id, numbers), label in zip(ppki.MANIPULATIVE_UNIT_LESSONS.items(), labels, strict=True)
        ]
        query = {"year": 2, "subject": ppki.SUBJECT}
        units = self.client.get("/api/options", query_string={
            **query, "kind": "units", "component": ppki.MANIPULATIVE_COMPONENT,
        }).json
        self.assertEqual([row["value"] for row in units], list(ppki.MANIPULATIVE_UNIT_LESSONS))
        selected = {**query, "unit": ppki.MANIPULATIVE_UNIT3, "lesson": "071"}
        self.assertEqual(self.client.get("/api/web/rph/pdf", query_string=selected).status_code, 200)
        endpoint = f"/api/rpt/2027/all/{ppki.RPT_MANIPULATIVE_CODE}/2.pdf"
        self.paid = False
        self.assertEqual(self.client.get(endpoint).status_code, 403)
        self.paid = True
        entry, = [row for row in self.client.get("/api/rpt/2027/catalog").json["subjects"]
                  if row["code"] == ppki.RPT_MANIPULATIVE_CODE]
        self.assertIn("32 PdP Unit 1–3", entry["years"][0]["note"])
        self.assertEqual(self.client.get(endpoint).status_code, 200)
        self.assertEqual(self.source_requests[-1][0], "rpt-manipulatif.pdf")

    def test_rph_word_pdf_and_trial_gate(self):
        prefix = "/api/web/rph/"
        available = self.client.get(prefix + "availability", query_string=self.selection)
        self.assertEqual(available.status_code, 200)
        self.assertEqual(available.json["formats"], ["word", "pdf"])
        for fmt in ("word", "pdf"):
            response = self.client.post(prefix + fmt, query_string=self.selection,
                                        json={"reflection": "Pemulihan esok."})
            self.assertEqual(response.status_code, 200, response.get_json(silent=True))
            render_request = self.source_requests[-1][1]
            self.assertEqual(render_request["selection"], self.selection)
            self.assertEqual(render_request["teacher"]["reflection"], "Pemulihan esok.")
            self.assertEqual(response.headers["X-RPH-Generator"], "telegram-native")
        self.paid, self.credits = False, 0
        before = len(self.source_requests)
        self.assertEqual(self.client.get(prefix + "word", query_string=self.selection).status_code, 403)
        self.assertEqual(len(self.source_requests), before)

    def test_rpt_list_paid_access_and_digest(self):
        path = f"/api/rpt/2027/all/{ppki.RPT_CODE}/2.pdf"
        self.paid = False
        self.assertEqual(self.client.get(path).status_code, 403)
        for paid in (False, True):
            self.paid = paid
            response = self.client.get("/api/rpt/2027/catalog")
            entry, = [s for s in response.json["subjects"] if s["code"] == ppki.RPT_CODE]
            self.assertEqual(entry["years"][0]["download_enabled"], paid)
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, self.pdf)
        self.assertEqual(response.headers["X-RPT-Source-SHA256"], sha256(self.pdf).hexdigest())
        self.assertEqual(response.headers["X-RPT-Personalization-Allowed"], "0")

    def test_unit_three_is_scoped_independently_and_rpt_expands(self):
        self.catalog["additional_units"] = [{
            "value": ppki.UNIT3, "label": "Unit 3 · Bersih Cermin Peribadi",
            "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}", "formats": ["word", "pdf"],
                         "textbook_ref": "Buku Teks hlm. 24–25"} for n in range(15, 19)],
        }]
        units = self.client.get("/api/options", query_string={"year": 2, "kind": "units",
                                "subject": ppki.SUBJECT, "component": ppki.COMPONENT})
        self.assertEqual([item["value"] for item in units.json], [ppki.UNIT, ppki.UNIT3])
        for unit, numbers in ((ppki.UNIT, range(1, 15)), (ppki.UNIT3, range(15, 19))):
            choices = self.client.get("/api/options", query_string={"year": 2, "kind": "pdp",
                                      "subject": ppki.SUBJECT, "unit": unit})
            self.assertEqual([int(item["value"]) for item in choices.json], list(numbers))
        selection = {**self.selection, "unit": ppki.UNIT3, "lesson": "018"}
        self.assertEqual(self.client.get("/api/web/rph/pdf", query_string=selection).status_code, 200)
        wrong_unit = dict(selection, unit=ppki.UNIT)
        self.assertEqual(self.client.get("/api/web/rph/pdf", query_string=wrong_unit).status_code, 503)
        pdf = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/2.pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertIn("UNIT_2_3_2027.pdf", pdf.headers["Content-Disposition"])
        self.assertEqual(self.source_requests[-1][0], "rpt-current.pdf")

    def test_unit_four_and_combined_rpt(self):
        self.catalog["additional_units"] = [
            {"value": unit, "label": label,
             "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}", "formats": ["word", "pdf"],
                          "textbook_ref": "Buku Teks"} for n in ppki.UNIT_LESSONS[unit]]}
            for unit, label in ((ppki.UNIT3, "Unit 3"), (ppki.UNIT4, "Unit 4 · Rumah Rubina"))
        ]
        opts = self.client.get("/api/options", query_string={"kind": "pdp", "year": 2,
                               "subject": ppki.SUBJECT, "unit": ppki.UNIT4})
        self.assertEqual([row["value"] for row in opts.json], ["019", "020", "021", "022", "023"])
        selection = {**self.selection, "unit": ppki.UNIT4, "lesson": "023"}
        for fmt in ("word", "pdf"):
            self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=selection).status_code, 200)
        response = self.client.get("/api/rpt/2027/catalog")
        entry, = [s for s in response.json["subjects"] if s["code"] == ppki.RPT_CODE]
        self.assertIn("23 PdP Unit 2–4", entry["years"][0]["note"])
        rpt = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/2.pdf")
        self.assertEqual(rpt.status_code, 200)
        self.assertIn("UNIT_2_3_4_2027.pdf", rpt.headers["Content-Disposition"])
        self.catalog["additional_units"].reverse()
        with self.assertRaises(ppki.NativeRPHUnavailable):
            ppki.catalog()

    def test_unit_five_and_combined_rpt(self):
        self.catalog["additional_units"] = [
            {"value": unit, "label": label,
             "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}", "formats": ["word", "pdf"],
                          "textbook_ref": "Buku Teks"} for n in ppki.UNIT_LESSONS[unit]]}
            for unit, label in ((ppki.UNIT3, "Unit 3"), (ppki.UNIT4, "Unit 4 · Rumah Rubina"),
                                (ppki.UNIT5, "Unit 5 · Budi Pekerti Mulia"))
        ]
        opts = self.client.get("/api/options", query_string={"kind": "pdp", "year": 2,
                               "subject": ppki.SUBJECT, "unit": ppki.UNIT5})
        self.assertEqual([row["value"] for row in opts.json], ["024", "025", "026", "027", "028", "029"])
        selection = {**self.selection, "unit": ppki.UNIT5, "lesson": "029"}
        for fmt in ("word", "pdf"):
            self.assertEqual(self.client.get(f"/api/web/rph/{fmt}", query_string=selection).status_code, 200)
        response = self.client.get("/api/rpt/2027/catalog")
        entry, = [s for s in response.json["subjects"] if s["code"] == ppki.RPT_CODE]
        self.assertIn("29 PdP Unit 2–5", entry["years"][0]["note"])
        rpt = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/2.pdf")
        self.assertEqual(rpt.status_code, 200)
        self.assertIn("UNIT_2_3_4_5_2027.pdf", rpt.headers["Content-Disposition"])
        unit_five = self.catalog["additional_units"][-1]
        complete = unit_five["lessons"]
        unit_five["lessons"] = complete[:4]
        self.assertEqual(len(ppki.catalog()["lessons_by_unit"][ppki.UNIT5]), 4)
        unit_five["lessons"] = complete[:5]
        with self.assertRaises(ppki.NativeRPHUnavailable):
            ppki.catalog()
        unit_five["lessons"] = complete
        self.catalog["additional_units"].reverse()
        with self.assertRaises(ppki.NativeRPHUnavailable):
            ppki.catalog()

    def test_unit_one_display_order_and_complete_rpt(self):
        self.catalog["additional_units"] = [
            {"value": unit, "label": label,
             "lessons": [{"value": f"{n:03d}", "label": f"PdP {n:03d}", "formats": ["word", "pdf"],
                          "textbook_ref": "Buku Teks"} for n in ppki.UNIT_LESSONS[unit]]}
            for unit, label in ((ppki.UNIT3, "Unit 3"), (ppki.UNIT4, "Unit 4"), (ppki.UNIT5, "Unit 5"),
                                (ppki.UNIT1, "Unit 1 · Mari Belajar"))
        ]
        units = self.client.get("/api/options", query_string={
            "kind": "units", "year": 2, "subject": ppki.SUBJECT, "component": ppki.COMPONENT,
        })
        self.assertEqual([row["value"] for row in units.json],
                         [ppki.UNIT1, ppki.UNIT, ppki.UNIT3, ppki.UNIT4, ppki.UNIT5])
        choices = self.client.get("/api/options", query_string={
            "kind": "pdp", "year": 2, "subject": ppki.SUBJECT, "unit": ppki.UNIT1,
        })
        self.assertEqual([row["value"] for row in choices.json], [f"{n:03d}" for n in range(30, 40)])
        selection = {**self.selection, "unit": ppki.UNIT1, "lesson": "039"}
        self.assertEqual(self.client.get("/api/web/rph/word", query_string=selection).status_code, 200)
        response = self.client.get("/api/rpt/2027/catalog")
        entry, = [row for row in response.json["subjects"] if row["code"] == ppki.RPT_CODE]
        self.assertIn("39 PdP Unit 1–5", entry["years"][0]["note"])
        rpt = self.client.get(f"/api/rpt/2027/all/{ppki.RPT_CODE}/2.pdf")
        self.assertEqual(rpt.status_code, 200)
        self.assertIn("UNIT_1_2_3_4_5_2027.pdf", rpt.headers["Content-Disposition"])

    def test_missing_catalog_hides_rpt_and_blocks_fake_pdp(self):
        self.catalog["lessons"].pop()
        selection = self.client.get("/api/web/rph/availability", query_string=self.selection)
        self.assertEqual(selection.status_code, 503)
        response = self.client.get("/api/rpt/2027/catalog")
        self.assertNotIn(ppki.RPT_CODE, [s["code"] for s in response.json["subjects"]])

    def test_year_five_malay_routes_to_reviewed_local_catalog(self):
        sample = [{"value": "1", "label": "Sayang Semua", "lessons": [
            {"value": "001", "label": "Dengar dan respons", "formats": ["word", "pdf"]},
        ]}]

        def local(year, subject):
            return sample if (year, subject) == (5, ppki.MALAY_SUBJECT) else []

        with patch.object(ppki, "local_catalog", side_effect=local):
            choices = self.client.get("/api/options", query_string={
                "kind": "pdp", "year": 5, "subject": ppki.MALAY_SUBJECT, "unit": "1",
            })
            self.assertEqual(choices.status_code, 200)
            self.assertEqual([row["value"] for row in choices.json], ["001"])
            self.assertEqual(ppki.validate_selection(5, ppki.MALAY_SUBJECT, "1", "001")["value"], "001")
            with self.assertRaises(ValueError):
                ppki.validate_selection(5, ppki.MALAY_SUBJECT, "1", "999")
    def test_kha_year_four_keeps_stable_jahitan_ids(self):
        subject = "KEMAHIRAN_HIDUP_ASAS_PPKI"
        sample = [{"value":"3","label":"Jahitan","lessons":[
            {"value":f"{n:03d}","label":f"Jahitan {n}","formats":["word","pdf"]} for n in range(17,25)
        ]}]
        with patch.object(ppki, "local_catalog", side_effect=lambda y, s: sample if (y,s)==(4,subject) else []):
            q = {"kind":"pdp","year":4,"subject":subject,"unit":"3"}
            out = self.client.get("/api/options",query_string=q)
            self.assertEqual(out.status_code,200)
            self.assertEqual([z["value"] for z in out.json],[f"{n:03d}" for n in range(17,25)])
            with self.assertRaises(ValueError):
                ppki.validate_selection(4,subject,"3","016")


    def test_year_six_malay_uses_reviewed_catalog_without_year_five_change(self):
        sample = [{"value": "18", "label": "Mengurus Wang", "lessons": [
            {"value": "141", "label": "Syair berjimat", "formats": ["word", "pdf"]},
        ]}]
        for year in (5, 6):
            with patch.object(ppki, "local_catalog", side_effect=lambda y, s:
                              sample if (y, s) == (year, ppki.MALAY_SUBJECT) else []):
                query = {"kind": "pdp", "year": year, "subject": ppki.MALAY_SUBJECT, "unit": "18"}
                response = self.client.get("/api/options", query_string=query)
                self.assertEqual(response.status_code, 200)
                self.assertEqual([x["value"] for x in response.json], ["141"])
                with self.assertRaises(ValueError):
                    ppki.validate_selection(year, ppki.MALAY_SUBJECT, "18", "142")

    def test_year_four_malay_partial_menu_excludes_disputed_slot(self):
        sample = [{"value": "17", "label": "Produk Kita", "lessons": [
            {"value": "078", "label": "Kerongsang", "formats": ["word", "pdf"]},
            {"value": "080", "label": "Mari Beli", "formats": ["word", "pdf"]},
        ]}]
        with patch.object(ppki, "local_catalog", side_effect=lambda y, sub:
                          sample if (y, sub) == (4, ppki.MALAY_SUBJECT) else []):
            query = {"kind": "pdp", "year": 4, "subject": ppki.MALAY_SUBJECT, "unit": "17"}
            response = self.client.get("/api/options", query_string=query)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([x["value"] for x in response.json], ["078", "080"])
            with self.assertRaises(ValueError):
                ppki.validate_selection(4, ppki.MALAY_SUBJECT, "17", "079")
