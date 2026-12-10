"""Regression for the PJ RPT transition release without requiring private blobs."""
from web import rpt_kp2027_pj_sk as pj


def test_pj_rpt_falls_back_to_prior_pair_until_complete(monkeypatch):
    monkeypatch.setattr(pj, "enabled", lambda: True)
    selection = []
    original = {"docx": b"original-word", "pdf": b"original-pdf"}
    revised = {"docx": b"transisi-word", "pdf": b"transisi-pdf"}
    approved = [False]

    def read_pair(*, transisi):
        selection.append(transisi)
        if transisi and not approved[0]:
            raise ValueError("candidate incomplete or invalid")
        return revised if transisi else original

    try:
        monkeypatch.setattr(pj, "_verified_pair", read_pair)
        pj._pair.cache_clear()
        assert pj.document("pdf") == (original["pdf"], False)
        assert pj.document("docx") == (original["docx"], False)
        assert selection == [True, False]
        approved[0] = True
        selection.clear()
        pj._pair.cache_clear()
        assert pj.document("pdf") == (revised["pdf"], False)
        assert pj.document("docx") == (revised["docx"], False)
        assert selection == [True]
    finally:
        pj._pair.cache_clear()
