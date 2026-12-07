from io import BytesIO

import fitz
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from web.kp2027_pj_house_order import format_bytes, labels


def source():
    d = Document()
    t = d.add_table(rows=len(labels), cols=2)
    for i, label in enumerate(labels):
        t.cell(i, 0).text = label
        t.cell(i, 1).text = f'Original content {i}'
        shade = OxmlElement('w:shd')
        shade.set(qn('w:fill'), 'DAE8F4')
        t.cell(i, 0)._tc.get_or_add_tcPr().append(shade)
    f = BytesIO()
    d.save(f)
    return f.getvalue()


def test_three_boxes_and_preserved_rows_and_fill():
    def never(*args, **kwargs):
        raise AssertionError('Word must not invoke a PDF converter')
    w = format_bytes(source(), 'word', converter=never)
    d = Document(BytesIO(w))
    assert [len(t.rows) for t in d.tables] == [8, 4, 3]
    rows = [r for t in d.tables for r in t.rows]
    assert tuple(r.cells[0].text for r in rows) == labels
    assert [r.cells[1].text for r in rows] == [f'Original content {i}' for i in range(len(labels))]
    assert {r.cells[0]._tc.tcPr.find(qn('w:shd')).get(qn('w:fill')) for r in rows} == {'DAE8F4'}


def test_pdf_receives_same_master_and_rejects_overflow():
    original = source()
    expected = Document(BytesIO(format_bytes(original, 'word'))).element.xml
    def convert(master, pages, timeout):
        assert Document(BytesIO(master)).element.xml == expected
        assert pages == 1
        with fitz.open() as d:
            p = d.new_page(width=595.28, height=841.89)
            p.insert_text((40, 50), 'Pengukuhan / PBD Refleksi')
            return d.tobytes()
    assert format_bytes(original, 'pdf', converter=convert).startswith(b'%PDF-')
    def overflow(*args, **kwargs):
        with fitz.open() as d:
            d.new_page()
            d.new_page()
            return d.tobytes()
    try:
        format_bytes(original, 'pdf', converter=overflow)
    except ValueError as exc:
        assert 'one page' in str(exc)
    else:
        raise AssertionError('Overflow PDF was accepted')


if __name__ == '__main__':
    test_three_boxes_and_preserved_rows_and_fill()
    test_pdf_receives_same_master_and_rejects_overflow()
