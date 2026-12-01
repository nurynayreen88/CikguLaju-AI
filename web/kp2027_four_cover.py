"""Personalize only the four-subject QA cover; never modify teaching pages."""
import fitz
import html


def personalize_pdf(original, identity):
    from .kp2027_year1_rpt_personalize import _identity_fields
    school, teacher, state, logo = _identity_fields(identity)
    if not (school or teacher or state or logo):
        return original
    fields = [
        (school, 'NAMA SEKOLAH:', (370, 196, 476, 212), (45, 195, 797, 214), 'NAMA SEKOLAH: ' + school),
        (state, 'KUMPULAN: A DAN B     NEGERI:', (326, 275, 520, 291), (45, 274, 797, 293), 'KUMPULAN: A DAN B     NEGERI: ' + state),
        (teacher, 'NAMA GURU:', (381, 296, 464, 311), (45, 294, 797, 313), 'NAMA GURU: ' + teacher),
        (teacher, 'Disediakan oleh:      Disemak oleh:', (327, 337, 519, 353), (45, 336, 797, 355), 'Disediakan oleh: ' + teacher + '      Disemak oleh: '),
    ]
    with fitz.open(stream=original, filetype='pdf') as doc:
        page = doc[0]
        if abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.3)>2:
            raise ValueError('Unexpected four-subject cover dimensions')
        lines = {line['spans'][0]['text'].strip(): line['spans'][0]['bbox']
                 for b in page.get_text('dict')['blocks'] if 'lines' in b
                 for line in b['lines'] if len(line['spans']) == 1}
        if not {'VERSI SEMAKAN • BELUM DILULUSKAN', 'VERSI SEMAKAN PELAKSANAAN'} & lines.keys():
            raise ValueError('Unexpected four-subject cover version')
        if 'SEKOLAH RENDAH' in lines:
            for label in ('Disediakan oleh:', 'Disemak oleh:', 'Disahkan oleh:'):
                if label not in lines:
                    raise ValueError('Separate approval row missing: '+label)
            fields[-1] = (teacher, 'Disediakan oleh:', (375,338,467,354),
                          (45,337,797,355), 'Disediakan oleh: '+teacher)
        for value, label, erase, area, replacement in fields:
            if label not in lines or not fitz.Rect(erase).contains(fitz.Rect(lines[label])):
                raise ValueError('Four-subject cover marker changed: '+label)
            if value:
                page.add_redact_annot(fitz.Rect(erase), fill=(1,1,1), cross_out=False)
        if any(field[0] for field in fields):
            page.apply_redactions(images=0, graphics=0, text=0)
        for value, label, erase, area, replacement in fields:
            if not value:
                continue
            try:
                replacement.encode('cp1252')
            except UnicodeEncodeError:
                css = ('div { font-family: sans-serif; font-weight: bold; font-size: 11pt; '
                       'color: #20384f; text-align: center; margin: 0; padding: 0; line-height: 1.0; }')
                spare, scale = page.insert_htmlbox(fitz.Rect(area), '<div>'+html.escape(replacement)+'</div>', css=css, scale_low=0.55)
                if spare < 0:
                    raise ValueError('Four-subject Unicode identity field does not fit')
                continue
            for size in (11, 10, 9, 8, 7, 6):
                if fitz.get_text_length(replacement, fontname='hebo', fontsize=size) > 748:
                    continue
                shape = page.new_shape()
                if shape.insert_textbox(fitz.Rect(area), replacement, fontname='hebo', fontsize=size,
                                        color=(0.125,0.22,0.31), align=fitz.TEXT_ALIGN_CENTER) >= 0:
                    shape.commit(overlay=True)
                    break
            else:
                raise ValueError('Four-subject identity field does not fit')
        if logo:
            page.insert_image(fitz.Rect(35,42,105,112), stream=logo, keep_proportion=True, overlay=True)
        return doc.tobytes(garbage=3, deflate=True)
