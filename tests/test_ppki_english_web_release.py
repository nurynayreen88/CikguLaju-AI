"""Web PPKI English source contract and existing access gate, no network."""
import json
import unittest
from io import BytesIO
from unittest.mock import patch

from flask import Flask
from web import native_telegram_ppki_client as ppki
from web import unified_rph_web as rph


def source():
    return {"source": "ppki-subject-v1", "year": 2,
            "subject": ppki.ENGLISH_SUBJECT, "available": True,
            "units": [{"value": "1", "label": "Welcome Back", "lessons": [
                {"value": f"{n:03d}", "label": title, "textbook_ref": page,
                 "formats": ["word", "pdf"]}
                for n, title, page in [(1, "School song", "1"),
                                       (2, "School places", "2–3"),
                                       (3, "Reading directions", "4")]
            ]}]}


class TestPPKIEnglishWebRelease(unittest.TestCase):
    def test_catalog_scope_and_legacy_fallback(self):
        legacy = {"subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}]}
        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "_request", return_value=json.dumps(source()).encode()):
            self.assertEqual([x["value"] for x in ppki.get_options("subjects", 2)],
                             [ppki.ENGLISH_SUBJECT, ppki.SUBJECT])
            self.assertEqual(ppki.get_options("subjects", 3), legacy["subjects"])
            self.assertEqual(ppki.get_options("units", 2, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Welcome Back"}])
            for n in ("001", "002", "003"):
                self.assertEqual(ppki.validate_selection(2, ppki.ENGLISH_SUBJECT, "1", n)["value"], n)
            for year, unit, pdp in [(2, "1", "004"), (3, "1", "001"), (2, "2", "001")]:
                with self.assertRaises(ValueError):
                    ppki.validate_selection(year, ppki.ENGLISH_SUBJECT, unit, pdp)
        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "_request", side_effect=ppki.NativeRPHUnavailable("unavailable")):
            self.assertEqual(ppki.get_options("subjects", 2), legacy["subjects"])

    def test_year_three_local_english_does_not_shadow_year_two(self):
        legacy = {"subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}]}
        local = [{"value": "1", "label": "Hello Again",
                  "lessons": [{"value": "001", "label": "School greetings"}]}]

        def local_source(year, subject):
            return local if (year, subject) == (3, ppki.ENGLISH_SUBJECT) else []

        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "local_catalog", side_effect=local_source), patch.object(
                ppki, "_request", return_value=json.dumps(source()).encode()):
            for year, title in ((2, "Welcome Back"), (3, "Hello Again")):
                self.assertEqual([x["value"] for x in ppki.get_options("subjects", year)],
                                 [ppki.ENGLISH_SUBJECT, ppki.SUBJECT])
                self.assertEqual(ppki.get_options("units", year, ppki.ENGLISH_SUBJECT),
                                 [{"value": "1", "label": title}])
                self.assertEqual(ppki.validate_selection(year, ppki.ENGLISH_SUBJECT, "1", "001")["value"], "001")
            self.assertNotIn(ppki.ENGLISH_SUBJECT, [x["value"] for x in ppki.get_options("subjects", 4)])
        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "local_catalog", return_value=[]):
            self.assertEqual(ppki.get_options("subjects", 3), legacy["subjects"])
            self.assertEqual(ppki.get_options("units", 3, ppki.ENGLISH_SUBJECT), [])

    def test_year_four_release_is_scoped_independently(self):
        legacy = {"subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}]}

        def catalog_by_year(year, subject):
            if subject == ppki.ENGLISH_SUBJECT and year == 4:
                return [{"value": "1", "label": "Fun at the Park",
                         "lessons": [{"value": "001", "label": "Playground clues"}]}]
            return []

        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "local_catalog", side_effect=catalog_by_year), patch.object(
                ppki, "_request", return_value=json.dumps(source()).encode()):
            self.assertEqual(ppki.get_options("units", 4, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Fun at the Park"}])
            self.assertEqual(ppki.validate_selection(4, ppki.ENGLISH_SUBJECT, "1", "001")["value"], "001")
            self.assertEqual(ppki.get_options("subjects", 3), legacy["subjects"])
            self.assertEqual(ppki.get_options("units", 2, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Welcome Back"}])

    def test_year_five_is_independent_of_year_two_and_year_four(self):
        legacy = {"subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}]}
        unit = {"value": "1", "label": "Day and Night",
                "lessons": [{"value": "001", "label": "Listen to a day's routine"}]}

        def catalog_by_year(year, subject):
            return [unit] if (year, subject) == (5, ppki.ENGLISH_SUBJECT) else []

        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "local_catalog", side_effect=catalog_by_year), patch.object(
                ppki, "_request", return_value=json.dumps(source()).encode()):
            self.assertEqual(ppki.get_options("units", 5, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Day and Night"}])
            self.assertEqual(ppki.validate_selection(5, ppki.ENGLISH_SUBJECT, "1", "001")["value"], "001")
            self.assertEqual(ppki.get_options("subjects", 4), legacy["subjects"])
            self.assertEqual(ppki.get_options("subjects", 6), legacy["subjects"])
            self.assertEqual(ppki.get_options("units", 2, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Welcome Back"}])

    def test_year_six_is_independent_of_year_two_and_year_five(self):
        legacy = {"subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}]}
        unit = {"value": "1", "label": "Making New Friends",
                "lessons": [{"value": "001", "label": "Listen to a fictional visit"}]}

        def catalog_by_year(year, subject):
            return [unit] if (year, subject) == (6, ppki.ENGLISH_SUBJECT) else []

        with patch.object(ppki, "catalog", return_value=legacy), patch.object(
                ppki, "local_catalog", side_effect=catalog_by_year), patch.object(
                ppki, "_request", return_value=json.dumps(source()).encode()):
            self.assertEqual(ppki.get_options("units", 6, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Making New Friends"}])
            self.assertEqual(ppki.validate_selection(6, ppki.ENGLISH_SUBJECT, "1", "001")["value"], "001")
            self.assertEqual(ppki.get_options("subjects", 4), legacy["subjects"])
            self.assertEqual(ppki.get_options("subjects", 5), legacy["subjects"])
            self.assertEqual(ppki.get_options("units", 2, ppki.ENGLISH_SUBJECT),
                             [{"value": "1", "label": "Welcome Back"}])

    def test_existing_download_gate(self):
        app = Flask(__name__)
        app.register_blueprint(rph.create_blueprint())
        client = app.test_client()
        query = {"year": "2", "subject": ppki.ENGLISH_SUBJECT,
                 "unit": "1", "lesson": "001", "teacher_students": "6"}
        account = {"telegram_user_id": 42, "free_remaining": 0}
        with patch.object(rph, "_account", return_value=(account, None)), patch.object(
                ppki, "_request", return_value=json.dumps(source()).encode()), patch.object(
                ppki, "request_rph", return_value=BytesIO(b"%PDF-test")) as render:
            with patch.object(rph, "_has_paid_access", return_value=False):
                available = client.get("/api/web/rph/availability", query_string=query)
                self.assertEqual(available.status_code, 200)
                self.assertFalse(available.get_json()["download_allowed"])
                self.assertEqual(client.get("/api/web/rph/pdf", query_string=query).status_code, 403)
                render.assert_not_called()
            with patch.object(rph, "_has_paid_access", return_value=True), patch(
                    "web.rph_reflection_universal.personalize_verified_document",
                    side_effect=lambda doc, *_: doc):
                available = client.get("/api/web/rph/availability", query_string=query)
                self.assertEqual(available.status_code, 200)
                self.assertTrue(available.get_json()["download_allowed"])
                self.assertEqual(client.get("/api/web/rph/pdf",
                    query_string={**query, "lesson": "004"}).status_code, 503)
                render.assert_not_called()
                response = client.get("/api/web/rph/pdf", query_string=query)
                self.assertEqual(response.status_code, 200)
                self.assertIn("BAHASA_INGGERIS_PPKI", response.headers["Content-Disposition"])
                self.assertEqual(response.headers["X-RPH-Access-Mode"], "paid")
                render.assert_called_once()


    def test_expanded_catalog_exact_units_and_backward_compatibility(self):
        obj = source()
        for unit, title, start, end in [("2", "My Body", 4, 7),
                                        ("3", "My Big Family", 8, 11),
                                        ("4", "Good Manners", 12, 16),
                                        ("5", "Clothes We Wear", 17, 22),
                                        ("6", "Colours Everywhere", 23, 27),
                                        ("7", "Fruits and Vegetables", 28, 32),
                                        ("8", "Count Together", 33, 38),
                                        ("9", "Months of the Year", 39, 42),
                                        ("10", "Work We Do", 43, 47),
                                        ("11", "Going Around", 48, 52),
                                        ("12", "Animals I Love", 53, 57)]:
            obj["units"].append({"value": unit, "label": title, "lessons": [
                {"value": f"{n:03d}", "label": f"Lesson {n}", "textbook_ref": str(n),
                 "formats": ["word", "pdf"]} for n in range(start, end + 1)]})
        with patch.object(ppki, "_request", return_value=json.dumps(obj).encode()):
            self.assertEqual([u["value"] for u in ppki.get_options("units", 2, ppki.ENGLISH_SUBJECT)], [str(n) for n in range(1, 13)])
            self.assertEqual(ppki.validate_selection(2, ppki.ENGLISH_SUBJECT, "12", "057")["value"], "057")
            with self.assertRaises(ValueError):
                ppki.validate_selection(2, ppki.ENGLISH_SUBJECT, "1", "004")
        obj["units"][2]["lessons"][0]["value"] = "999"
        with patch.object(ppki, "_request", return_value=json.dumps(obj).encode()):
            with self.assertRaises(ppki.NativeRPHUnavailable):
                ppki.english_catalog(2)


    def test_malay_menu_and_source_scope(self):
        bm = {"source": "ppki-subject-v1", "year": 2, "subject": ppki.MALAY_SUBJECT,
              "available": True, "units": []}
        for unit, (start, end) in enumerate(((1,6),(6,12),(12,16),(16,21),(21,26),(26,32)),1):
            bm["units"].append({"value": str(unit), "label": f"Unit {unit}", "lessons": [
                {"value": f"{n:03d}", "label": f"PdP {n}", "textbook_ref": str(n),
                 "formats": ["word", "pdf"]} for n in range(start, end)]})
        def request(path, *_):
            return json.dumps(bm if ppki.MALAY_SUBJECT in path else source()).encode()
        legacy = {"subjects": [{"value": ppki.SUBJECT, "label": "Pengurusan Kehidupan"}]}
        with patch.object(ppki, "catalog", return_value=legacy), patch.object(ppki, "_request", side_effect=request):
            self.assertEqual([x["value"] for x in ppki.get_options("subjects", 2)],
                             [ppki.ENGLISH_SUBJECT, ppki.MALAY_SUBJECT, ppki.SUBJECT])
            self.assertEqual(len(ppki.get_options("units", 2, ppki.MALAY_SUBJECT)), 6)
            self.assertEqual(ppki.validate_selection(2, ppki.MALAY_SUBJECT, "6", "031")["value"], "031")
            for unit, pdp in [("1", "006"), ("7", "032"), ("6", "032")]:
                with self.assertRaises(ValueError):
                    ppki.validate_selection(2, ppki.MALAY_SUBJECT, unit, pdp)
        app = Flask(__name__)
        app.register_blueprint(rph.create_blueprint())
        client = app.test_client()
        query = {"year": "2", "subject": ppki.MALAY_SUBJECT, "unit": "6",
                 "lesson": "031", "teacher_students": "6"}
        with patch.object(rph, "_account", return_value=({"telegram_user_id": 42, "free_remaining": 0}, None)), patch.object(
                ppki, "_request", side_effect=request), patch.object(ppki, "request_rph", return_value=BytesIO(b"%PDF-test")) as render:
            with patch.object(rph, "_has_paid_access", return_value=False):
                self.assertEqual(client.get("/api/web/rph/pdf", query_string=query).status_code, 403)
                render.assert_not_called()
            with patch.object(rph, "_has_paid_access", return_value=True), patch(
                    "web.rph_reflection_universal.personalize_verified_document", side_effect=lambda doc, *_: doc):
                result = client.get("/api/web/rph/pdf", query_string=query)
                self.assertEqual(result.status_code, 200)
                self.assertIn(ppki.MALAY_SUBJECT, result.headers["Content-Disposition"])
                render.assert_called_once()
