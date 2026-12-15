import base64
import hashlib
import io
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from web import rpt_kp2027_core_transisi as mod

CONFIG = dict(account_backend="supabase", supabase_url="https://test.invalid",
              supabase_key="mock-key-not-a-real-credential")
SUBJECT = "matematik"
EMPTY = ("", "", "", None)
PAYLOADS = dict(pdf=b"%PDF-fixture", docx=b"PK\x03\x04fixture")


@pytest.fixture
def rows(monkeypatch):
    pins = {fmt: (hashlib.sha256(data).hexdigest(), len(data))
            for fmt, data in PAYLOADS.items()}
    monkeypatch.setattr(mod, "PINS", {SUBJECT: pins})
    return [dict(format=fmt, sha256=pins[fmt][0],
                 payload_b64=base64.b64encode(data).decode())
            for fmt, data in PAYLOADS.items()]


def transport(rows):
    class Response(io.BytesIO):
        status = 200

    def fetch(req, timeout):
        url = urlsplit(req.full_url)
        assert url.hostname == "test.invalid" and url.path == "/rest/v1/" + mod.TABLE
        query = parse_qs(url.query)
        assert query["subject"] == ["eq."+SUBJECT]
        assert query["release_state"] == ["eq.approved"]
        assert req.get_header("Apikey") == CONFIG["supabase_key"]
        return Response(json.dumps(rows).encode())
    return fetch


@pytest.mark.parametrize("fmt", ("docx", "pdf"))
def test_serves_pinned_pair(rows, fmt):
    assert mod.document(CONFIG, SUBJECT, fmt, EMPTY, opener=transport(rows)) == PAYLOADS[fmt]


@pytest.mark.parametrize("failure", ("empty", "partial", "duplicate", "digest", "tampered"))
def test_candidate_only_accepted_as_complete_valid_pair(rows, failure):
    if failure == "empty":
        rows.clear()
    elif failure == "partial":
        rows.pop()
    elif failure == "duplicate":
        rows[1] = rows[0].copy()
    elif failure == "digest":
        rows[0]["sha256"] = "0" * 64
    else:
        rows[1]["payload_b64"] = base64.b64encode(b"PK\x03\x04tamper!").decode()
    assert mod.document(CONFIG, SUBJECT, "pdf", EMPTY, opener=transport(rows)) is None


def test_unrelated_subject_and_non_supabase_never_request_private_payload(rows):
    def never(*args, **kwargs):
        pytest.fail("unexpected network access")
    assert mod.document(CONFIG, "iban_sk", "pdf", EMPTY, opener=never) is None
    assert mod.document({}, SUBJECT, "pdf", EMPTY, opener=never) is None
    assert mod.document(CONFIG, SUBJECT, "zip", EMPTY, opener=never) is None

@pytest.mark.parametrize("subject", tuple(mod.REVISED_PINS))
def test_revised_uses_separate_private_registry(subject):
    def fetch(req, timeout):
        parsed = urlsplit(req.full_url)
        assert parsed.path == "/rest/v1/" + mod.REVISED_TABLE
        assert parse_qs(parsed.query)["subject"] == ["eq."+subject]
        class Empty(io.BytesIO):
            status = 200
        return Empty(b"[]")
    assert mod.document(CONFIG, subject, "pdf", EMPTY, opener=fetch) is None

@pytest.mark.parametrize("subject", tuple(mod.SJKC_PINS))
def test_sjkc_transition_requires_exact_original(subject):
    def never(*args, **kwargs):
        pytest.fail("The private transition registry must not load for a changed prior RPT")
    assert mod.sjkc_document(CONFIG, subject, "pdf", "other", opener=never) is None


@pytest.mark.parametrize("subject", tuple(mod.SJKC_PINS))
def test_sjkc_uses_only_the_approved_sjkc_registry(subject):
    def fetch(req, timeout):
        url = urlsplit(req.full_url)
        expected = mod.BC_BILINGUAL_TABLE if subject == "bc_sjkc" else mod.SJKC_TABLE
        assert url.path == "/rest/v1/" + expected
        assert parse_qs(url.query)["subject"] == ["eq."+subject]
        class Empty(io.BytesIO):
            status = 200
        return Empty(b"[]")
    assert mod.sjkc_document(CONFIG, subject, "pdf", mod.SJKC_ORIGINAL_WORD[subject], opener=fetch) is None
