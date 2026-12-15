"""Regression coverage for the separately approved Bright Minds SK single-document overlay."""
import hashlib
from io import BytesIO
import json
from unittest.mock import MagicMock

from docx import Document

from web import kp2027_english_sk_book_individual as a3


def revision_content():
    return json.dumps({
        "archive_sha256": a3.DIGEST,
        "lessons": [[n, "b" * 64, "1. Mark the matching clue.", "2. Use it to verify your answer."]
                    for n in a3.LESSONS],
    }, separators=(",", ":"))


def pin(s):
    return hashlib.sha256(s.encode()).hexdigest()


def document_bytes():
    doc = Document()
    out = BytesIO()
    doc.add_table(1, 2)
    doc.add_table(9, 2)
    activity = doc.add_table(4, 3)
    row = activity.rows[1].cells
    row[0].text = "Main Activities"
    lines = ("Activity 1", "1. First.", "2. Next.", "Activity 2", "1. Open.", "2. Read.",
             "3. Close.", "Activity 3", "1. Try. Check that pupils make their own decisions.")
    for i, line in enumerate(lines):
        p = row[1].paragraphs[0] if i == 0 else row[1].add_paragraph()
        p.add_run(line)
    assessment = doc.add_table(2, 2)
    assessment.rows[1].cells[1].text = "Teacher's manual reflection stays."
    doc.save(out)
    return out.getvalue()


def test_decode_exact_schema_guard():
    s = revision_content()
    items = a3.decode_payload(s, pin(s))
    assert set(items) == set(range(1, 151)) - {16, 17, 18, 19}
    bad = s.replace(a3.DIGEST, "f" * 64)
    for payload, expected in ((s, "0" * 64), (bad, pin(bad)), ("[]", pin("[]"))):
        try:
            a3.decode_payload(payload, expected)
        except ValueError:
            continue
        raise AssertionError("invalid data accepted")


def test_disabled_wrong_role_and_excluded_lessons_do_not_fetch(monkeypatch):
    fetch = MagicMock()
    monkeypatch.setattr(a3, "_approved", fetch)
    config = {"supabase_url": a3.HOST, "supabase_key": "service-role-local-fixture" * 3}
    monkeypatch.delenv(a3.FLAG, raising=False)
    assert a3.approved_revision(config, 1) is None
    monkeypatch.setenv(a3.FLAG, pin(revision_content()))
    assert a3.approved_revision(config, 16) is None
    assert a3.approved_revision({"supabase_url": a3.HOST, "supabase_key": "sb_publishable_" + "a" * 60}, 1) is None
    assert a3.approved_revision({"supabase_url": "https://example.com", "supabase_key": config["supabase_key"]}, 1) is None
    fetch.assert_not_called()


def test_approved_exact_pin_reuses_small_private_fetch_and_revalidates(monkeypatch):
    s = revision_content()
    expected = pin(s)
    file = MagicMock()
    file.status = 200
    file.read.return_value = json.dumps([{"payload": s}]).encode()
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value = file
    monkeypatch.setattr(a3, "build_opener", lambda _: opener)
    monkeypatch.setenv(a3.FLAG, expected)
    config = {"supabase_url": a3.HOST, "supabase_key": "fixture-role-secret" * 4}
    monkeypatch.setattr(a3, "monotonic", lambda: 0)
    a3._approved.cache_clear()
    try:
        assert a3.approved_revision(config, 1)[0] == "b" * 64
        assert a3.approved_revision(config, 2)[0] == "b" * 64
        assert opener.open.call_count == 1
        req = opener.open.call_args.args[0]
        assert f"revision_sha256=eq.{expected}" in req.full_url
        assert "approval_status=eq.approved" in req.full_url
        assert req.get_header("Apikey") == config["supabase_key"]
        monkeypatch.setattr(a3, "monotonic", lambda: 61)
        file.read.return_value = b"[]"
        assert a3.approved_revision(config, 1) is None
    finally:
        a3._approved.cache_clear()


def test_update_two_steps_only_and_guard_against_wrong_source():
    raw = document_bytes()
    s = revision_content()
    spec = a3.decode_payload(s, pin(s))[1]
    unchanged, steps = a3.apply_revision(raw, "a" * 64, spec)
    assert unchanged == raw and steps == []
    out, steps = a3.apply_revision(raw, "b" * 64, spec)
    before = Document(BytesIO(raw))
    after = Document(BytesIO(out))
    assert len(steps) == 2
    assert after.tables[2].rows[1].cells[1].text.splitlines()[-2:] == steps
    assert after.tables[2].rows[1].cells[1].text.splitlines()[:-2] == before.tables[2].rows[1].cells[1].text.splitlines()[:-1]
    assert after.tables[3].rows[1].cells[1].text == "Teacher's manual reflection stays."


def test_production_default_is_scoped_and_explicit_empty_disables(monkeypatch):
    monkeypatch.delenv(a3.FLAG, raising=False)
    monkeypatch.setenv("RENDER_SERVICE_ID", a3.PRODUCTION_SERVICE_ID)
    monkeypatch.setenv("RENDER_GIT_BRANCH", "preview")
    assert a3.rollout_pin() == ""
    monkeypatch.setenv("RENDER_GIT_BRANCH", a3.PRODUCTION_BRANCH)
    monkeypatch.setenv("RENDER_SERVICE_ID", "srv-preview")
    assert a3.rollout_pin() == ""
    monkeypatch.setenv("RENDER_SERVICE_ID", a3.PRODUCTION_SERVICE_ID)
    assert a3.rollout_pin() == a3.PRODUCTION_PIN
    monkeypatch.setenv(a3.FLAG, "")
    assert a3.rollout_pin() == ""


def test_pinned_production_still_needs_an_approved_row(monkeypatch):
    monkeypatch.delenv(a3.FLAG, raising=False)
    monkeypatch.setenv("RENDER_SERVICE_ID", a3.PRODUCTION_SERVICE_ID)
    monkeypatch.setenv("RENDER_GIT_BRANCH", a3.PRODUCTION_BRANCH)
    approved = MagicMock(return_value={})
    monkeypatch.setattr(a3, "_approved", approved)
    config = {"supabase_url": a3.HOST, "supabase_key": "x" * 40}
    assert a3.approved_revision(config, 1) is None
    assert approved.call_args.args[2] == a3.PRODUCTION_PIN
    approved.reset_mock()
    assert a3.approved_revision(config, 16) is None
    approved.assert_not_called()
