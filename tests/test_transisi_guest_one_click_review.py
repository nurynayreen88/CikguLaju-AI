"""Unit tests for admin review; all network, database and web dependencies are stubs."""
import ast
import re
from pathlib import Path
from types import SimpleNamespace


class HttpError(Exception):
    def __init__(self, code):
        self.code = code


def abort(code, _msg=None):
    raise HttpError(code)


def setup(form, *, current="review_pending", receipt_is_valid=True, duplicate=""):
    calls = []
    item = {"reference": "TR-0123456789ABCDEF", "status": current, "amount_sen": 500, "receipt_sha": "a" * 64}

    def legacy_get(_conf, _method, params):
        calls.append(("lookup", params))
        return [{"id": "other"}] if duplicate and duplicate in params else []

    def proof(_conf, _item):
        calls.append(("verify-proof",))
        if not receipt_is_valid:
            abort(409)

    env = {
        "abort": abort, "re": re,
        "guest_admin": lambda: ("config", 42),
        "legacy": SimpleNamespace(post_limit=lambda n: calls.append(("form-limit", n)),
                                  _rakan_receipt_exists=lambda *_: duplicate == "rakan",
                                  _rest=legacy_get, REF=re.compile(r"[A-Z0-9]{6,64}\Z")),
        "row": lambda *_: item, "request": SimpleNamespace(form=form),
        "validated_proof": proof, "now_iso": lambda: "now",
        "change": lambda *args: calls.append(("change", *args)), "url_for": lambda *a, **kw: kw,
        "redirect": lambda url, code: (url, code),
    }
    source = (Path(__file__).resolve().parents[1] / "web" / "transisi_guest_checkout.py").read_text()
    tree = ast.parse(source)
    f = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "admin_review")
    f.decorator_list = []
    exec(compile(ast.Module(body=[f], type_ignores=[]), "checkout.py", "exec"), env)
    return env["admin_review"], calls


def rejected(status, form, **kw):
    call, events = setup(form, **kw)
    try:
        call("order")
    except HttpError as e:
        assert e.code == status
    else:
        raise AssertionError("Accepted an invalid request")
    assert not any(x[0] == "change" for x in events)


def test_one_click():
    call, events = setup({"proof": "a" * 64, "decision": "approved_by_order_reference"})
    assert call("order") == ({"status": "approved"}, 303)
    assert events[-1][-2:] == ("review_pending", {
        "status": "approved", "reviewer_id": 42, "reviewed_at": "now", "review_method": "bank_order_reference",
    })
    assert ("verify-proof",) in events


def test_invalid_and_duplicates():
    good = {"proof": "a" * 64, "decision": "approved_by_order_reference"}
    rejected(409, dict(good, proof="b"*64))
    rejected(409, good, current="approved")
    rejected(409, good, receipt_is_valid=False)
    rejected(409, good, duplicate="receipt_sha")
    rejected(409, good, duplicate="rakan")
    rejected(400, dict(good, decision="anything_else"))


def test_legacy_and_rejection():
    call, events = setup({"proof": "a" * 64, "decision": "approved", "bank_ref": "ABC 1234", "confirm": "1"})
    assert call("order") == ({"status": "approved"}, 303)
    assert events[-1][-1]["bank_ref"] == "ABC1234"
    rejected(409, {"proof": "a" * 64, "decision": "approved", "bank_ref": "ABC 1234", "confirm": "1"}, duplicate="bank_ref")
    call, events = setup({"proof": "a" * 64, "decision": "rejected"})
    assert call("order") == ({"status": "rejected"}, 303)
    assert events[-1][-1]["status"] == "rejected"
    assert "review_method" not in events[-1][-1]


if __name__ == "__main__":
    test_one_click()
    test_invalid_and_duplicates()
    test_legacy_and_rejection()
    print("10 approval/guard/legacy scenarios passed")
