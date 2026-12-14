"""Offline rollback tests for the two private house layout editions."""
from io import BytesIO

import pytest
from docx import Document

from web import kp2027_iban_sk_assets, kp2027_iban_sk_http
from web import kp2027_tamil_sk_assets, kp2027_tamil_sk_http

EDITIONS = [
    (kp2027_iban_sk_assets, kp2027_iban_sk_http),
    (kp2027_tamil_sk_assets, kp2027_tamil_sk_http),
]


@pytest.mark.parametrize("assets,http", EDITIONS)
def test_switch_never_exposes_incomplete_candidate(monkeypatch, assets, http):
    tries = []
    blocked = [True]

    def load_rows(config, asset_id=None, opener=None, *, house=False):
        tries.append(("inventory", house))
        if blocked[0]:
            raise assets.Unavailable("not fully pinned")
        return [{"asset_id": name} for name in assets.HOUSE_PINS]

    def load_rph(config, item, ext, opener, *, house=False):
        tries.append(("download", house))
        return b"new" if house else b"old"

    monkeypatch.setattr(assets, "_rows", load_rows)
    monkeypatch.setattr(assets, "_rph", load_rph)
    monkeypatch.delenv(assets.HOUSE_SWITCH, raising=False)
    assert assets.rph_document({}, 1, "docx") == b"old"
    assert tries == [("download", False)]
    tries.clear()
    monkeypatch.setenv(assets.HOUSE_SWITCH, "1")
    assert assets.rph_document({}, 1, "docx") == b"old"
    assert tries == [("inventory", True), ("download", False)]
    tries.clear()
    blocked[0] = False
    assert assets.rph_document({}, 1, "docx") == b"new"
    assert tries == [("inventory", True), ("download", True)]


@pytest.mark.parametrize("assets,http", EDITIONS)
def test_new_layout_preserves_default_reflection_and_replaces_manual(assets, http):
    master = Document()
    header = master.add_table(rows=1, cols=2).cell(0, 1)
    header.text = "Maklumat Kelas"
    fields = {"Kelas:": "1 Amanah", "Tarikh:": "1 Februari", "Masa:": "08:00–08:30", "Bil. Murid:": "25"}
    for tag in fields:
        header.add_paragraph(tag + " ________")
    master.add_table(rows=8, cols=2)
    master.add_table(rows=3, cols=2)
    follow = master.add_table(rows=2, cols=2)
    follow.cell(1, 0).text = "Refleksi"
    follow.cell(1, 1).text = "___ / ___ murid memadankan 3 daripada 4 bunyi."
    source = BytesIO()
    master.save(source)
    for manual in ["", "18 murid menguasai kriteria ini."]:
        result = Document(BytesIO(http._word(source.getvalue(), {**fields, "_reflection": manual})))
        assert result.tables[3].cell(1, 1).text == (manual or follow.cell(1, 1).text)
        assert all(tag + " " + value in result.tables[0].cell(0, 1).text for tag, value in fields.items())
