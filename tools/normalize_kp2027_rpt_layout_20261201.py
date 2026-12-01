"""Layout-only migration for the four KP2027 combined RPTs. No publish side effects."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import argparse
import json
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

def normalize(doc):
    assert doc.paragraphs[0].text == 'CIKGULAJU • KP2027'
    assert doc.paragraphs[10].text.startswith('Disediakan oleh:')
    doc.paragraphs[0].runs[0].text = 'SEKOLAH RENDAH'
    p = doc.paragraphs[10]
    p.runs[0].text = 'Disediakan oleh:\nDisemak oleh:\nDisahkan oleh:'
    p.paragraph_format.line_spacing = 1.45
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    table = doc.tables[0]
    rows = table.rows
    original = [[c.text for c in r.cells] for r in rows]
    assert len(original[0]) == 5 and original[0][1] in ('Tarikh A / B','Dates A / B')
    groups = []
    i = 1
    while i < len(rows):
        j = i+1
        while j < len(rows) and original[j][1] == original[i][1]:
            j += 1
        groups.append((i,j))
        if j-i > 1:
            for k in range(i+1,j):
                rows[k].cells[1].text = ''
            cell = rows[i].cells[1].merge(rows[j-1].cells[1])
            assert cell.text.strip() == original[i][1]
            for pp in list(cell.paragraphs)[1:]:
                if not pp.text:
                    pp._element.getparent().remove(pp._element)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        for k in range(i,j):
            tr = rows[k]._tr
            pr = tr.get_or_add_trPr()
            if pr.find(qn('w:cantSplit')) is None:
                pr.append(OxmlElement('w:cantSplit'))
            for tc in tr.tc_lst:
                for p_xml in tc.p_lst:
                    ppr = p_xml.get_or_add_pPr()
                    keep = ppr.find(qn('w:keepNext'))
                    if keep is None:
                        keep = OxmlElement('w:keepNext')
                        ppr.append(keep)
                    keep.set(qn('w:val'), '1' if k < j-1 else '0')
        i = j
    doc.core_properties.author = ''
    doc.core_properties.last_modified_by = ''
    assert [[c.text for c in r.cells] for r in table.rows] == original
    return original, {'rows':len(rows)-1, 'week_groups':len(groups),
                      'merged_groups':sum(j-i>1 for i,j in groups)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = {}
    with ZipFile(args.source) as z:
        for name in z.namelist():
            if not name.endswith('.docx'):
                continue
            assert Path(name).name == name
            doc = Document(BytesIO(z.read(name)))
            original, audit = normalize(doc)
            path = args.output/name
            doc.save(path)
            assert [[c.text for c in r.cells] for r in Document(path).tables[0].rows] == original
            report[name] = audit
    assert len(report) == 4
    assert sum(v['merged_groups'] for v in report.values()) == 152
    (args.output/'audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
