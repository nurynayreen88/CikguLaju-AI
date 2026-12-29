"""Isolated tests: no external service, real token or production writes."""
import unittest
from tools.railway_private_smoke import MARKER, check_isolated, restrict

class PrivateSmokeTests(unittest.TestCase):
    def test_explicit_marker(self):
        for config in ({}, {MARKER: "0"}):
            with self.assertRaises(RuntimeError):
                check_isolated(config)
        check_isolated({MARKER: "1", "PORT": "8080"})

    def test_reject_credentials_and_approval_flags(self):
        for key in (
            "SUPABASE_SECRET_KEY", "CIKGULAJU_WEB_SESSION_SECRET",
            "CIKGULAJU_UNIVERSAL_MATH_RELEASE_APPROVED",
            "CIKGULAJU_UPPER_5P_STAGE_APPROVED", "CIKGULAJU_WEB_BOT_TOKEN",
            "GOOGLE_APPLICATION_CREDENTIALS", "DATABASE_URL", "PIP_REQUIREMENT",
        ):
            with self.subTest(key=key):
                with self.assertRaises(RuntimeError):
                    check_isolated({MARKER: "1", key: "synthetic"})
    def test_paths_and_credentials(self):
        received = []
        def source(env, respond):
            received.append(env)
            respond("200 OK", [("Content-Type", "text/plain")])
            return [b"source"]
        app = restrict(source)
        def call(method, path, query=""):
            status = []
            result = app({"REQUEST_METHOD": method, "PATH_INFO": path,
                          "QUERY_STRING": query, "HTTP_COOKIE": "synthetic",
                          "HTTP_AUTHORIZATION": "synthetic"},
                         lambda s, h: status.append(s))
            return status[0], result
        for path in ("/", "/healthz", "/readyz", "/api/auth/telegram/session"):
            self.assertEqual(call("GET", path), ("200 OK", [b"source"]))
        self.assertEqual(len(received), 4)
        self.assertTrue(all("HTTP_COOKIE" not in env and "HTTP_AUTHORIZATION" not in env
                            for env in received))
        for method, path, query in (
            ("POST", "/api/auth/email/login", ""),
            ("GET", "/transisi-tahun-1/zip", ""),
            ("GET", "/api/partner/word-zip", ""),
            ("GET", "/healthz", "unexpected=1"),
            ("POST", "/readyz", ""),
        ):
            self.assertEqual(call(method, path, query)[0], "403 Forbidden")
        self.assertEqual(len(received), 4)

if __name__ == "__main__":
    unittest.main()
