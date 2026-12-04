"""Word-master PDF for KSSR Arabic; fail closed before quota authorization."""
from io import BytesIO
from web import rpt_word_master_remote

def convert_verified_word(document):
    import fitz
    pdf = rpt_word_master_remote.convert(document.getvalue(), 1, timeout=22)
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if len(doc) != 1:
            raise ValueError("Arabic PDF page count")
        page = doc[0]
        if abs(page.rect.width-595.28)>2 or abs(page.rect.height-841.89)>2:
            raise ValueError("Arabic PDF must be A4")
        text = page.get_text()
        if "\ufffd" in text or sum("\u0600" <= ch <= "\u06ff" for ch in text) < 200:
            raise ValueError("Arabic PDF text unavailable")
        if not any("amiri" in str(font).lower() for font in page.get_fonts()):
            raise ValueError("Arabic font missing")
        for block in page.get_text("blocks"):
            if block[0]<5 or block[1]<5 or block[2]>page.rect.width-5 or block[3]>page.rect.height-5:
                raise ValueError("Arabic PDF text outside bounds")
    return BytesIO(pdf)
