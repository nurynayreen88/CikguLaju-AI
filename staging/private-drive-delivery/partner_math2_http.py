"""Unmounted HTTP pilot for exactly the approved class-2 Maths ZIP.

Factory callers must supply real auth/catalogue and quota callbacks for any
non-test preview. This module does not create users or grants, call Supabase,
open Drive sharing, or enable production. No legacy fallbacks are used by it.
"""
import json
from urllib.parse import parse_qs
from wsgiref.util import FileWrapper

from partner_unit_delivery import prepare_partner_unit_zip
from private_drive_assets import Unavailable
from private_drive_unit_registry import UNIT_PINS

PATH = "/api/web/rph/partner-word-zip"
SKU = ("kssr", "2", "MATH")
SELECT = dict(zip(("curriculum", "year", "subject"), SKU))
SIZE, PIN = UNIT_PINS[SKU]
NAME = "CikguLaju_RPH_Matematik_SK_Tahun_2_KSSR_Word.zip"
EDITION = "math2-tahun-unit-v3"

PRIVATE = [("Cache-Control", "private, no-store"),
           ("Referrer-Policy", "no-referrer"),
           ("X-Content-Type-Options", "nosniff")]


def reply(start, status, body):
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    start(status, PRIVATE + [("Content-Type", "application/json; charset=utf-8"),
                             ("Content-Length", str(len(payload)))])
    return [payload]


def make_math2_handler(*, origin, registry, entitlement, session_factory, reserve):
    """Use a fixed configured origin, not the request Host.

    entitlement(environ) must confirm an authenticated, currently eligible
    Rakan participant. reserve(environ) must call its trusted existing quota.
    """
    def app(environ, start):
        if environ.get("PATH_INFO") != PATH or SKU not in registry:
            return reply(start, "404 Not Found", {"error": "ZIP belum tersedia."})
        method = environ.get("REQUEST_METHOD")
        if method not in {"GET", "POST"}:
            return reply(start, "405 Method Not Allowed", {"error": "Permintaan tidak sah."})

        def allow():
            return entitlement(environ) is True

        try:
            if not allow():
                return reply(start, "401 Unauthorized", {"error": "Log masuk diperlukan."})
            if method == "GET":
                query = parse_qs(environ.get("QUERY_STRING", ""), max_num_fields=4)
                if query != {key: [value] for key, value in SELECT.items()}:
                    return reply(start, "404 Not Found", {"available": False})
                return reply(start, "200 OK", {"available": True, "word_count": 111,
                                                "delivery": "drive-" + EDITION})
            if (environ.get("HTTP_ORIGIN") != origin or environ.get("QUERY_STRING") or
                    environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip() != "application/json"):
                return reply(start, "400 Bad Request", {"error": "Permintaan tidak sah."})
            length = environ.get("CONTENT_LENGTH", "")
            if not length.isascii() or not length.isdecimal() or len(length) > 3 or not 0 < int(length) <= 350:
                return reply(start, "400 Bad Request", {"error": "Pilihan tidak sah."})
            try:
                selection = json.loads(environ["wsgi.input"].read(int(length)))
            except (ValueError, UnicodeError):
                return reply(start, "400 Bad Request", {"error": "Pilihan tidak sah."})
            if selection != {**SELECT, "layout": "tahun-unit"}:
                return reply(start, "404 Not Found", {"error": "Pilihan tidak tersedia."})
            result = prepare_partner_unit_zip(registry, selection=SKU, layout="tahun-unit",
                filename=NAME, size=SIZE, digest=PIN, allow=allow,
                session_factory=session_factory, reserve_once=lambda: reserve(environ))
        except (Unavailable, OSError, KeyError, TypeError, ValueError, AttributeError):
            return reply(start, "503 Service Unavailable", {"error": "ZIP belum tersedia."})

        if result.status == "denied":
            return reply(start, "403 Forbidden", {"error": "Akses tidak dibenarkan."})
        if result.status == "limit":
            return reply(start, "429 Too Many Requests", {"error": "Had muat turun sudah dicapai."})
        if result.status != "ready":
            return reply(start, "503 Service Unavailable", {"error": "ZIP belum tersedia."})
        try:
            start("200 OK", PRIVATE + [
                ("Content-Type", "application/zip"),
                ("Content-Disposition", 'attachment; filename="' + NAME + '"'),
                ("Content-Length", str(SIZE)),
                ("X-CikguLaju-Drive-Edition", EDITION),
            ])
        except BaseException:
            result.stream.close()
            raise
        return FileWrapper(result.stream, blksize=64*1024)
    return app
