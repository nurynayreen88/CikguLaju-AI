"""Delivery of approved upper Mathematics 5P pairs via the existing authenticated route."""
import os
from web.universal_material_catalog import is_visible
from web.universal_material_catalog_store import CatalogStore
from web.universal_material_delivery import download, MaterialUnavailable
from web.math_sk_y23_5p_archive import personalized_word
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from tools.import_materials_universal import PrivateStorage

FLAG="CIKGULAJU_UPPER_5P_DELIVERY_ENABLED"
PILOT=frozenset(f"SK27-MATH-Y4-L{n:03d}" for n in range(1,7))

def migrated(year,lesson):
    return os.getenv(FLAG,"0")=="1" and type(year) is int and year==4 and lesson in PILOT

def prefix(year,lesson):
    if type(year) is not int or year!=4 or lesson not in PILOT:
        raise MaterialUnavailable("Unsupported pilot")
    return f"kssr/sk/{year}/matematik/{lesson}/rph_5p/"

def secret():
    return os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY","")

def available(year,lesson,store=None):
    if not migrated(year,lesson):
        return False
    cat=(store or CatalogStore(secret())).load()
    p=prefix(year,lesson)
    return all(is_visible(cat,p+fmt) for fmt in ("word","pdf"))

def render(year,lesson,fmt,teacher,*,authorize,store=None,storage=None,converter=None):
    if not migrated(year,lesson) or fmt not in ("word","pdf"):
        raise MaterialUnavailable("Pilot unavailable")
    parsed=parse_teacher_fields(teacher)
    cat=(store or CatalogStore(secret())).load()
    p=prefix(year,lesson)
    if not all(is_visible(cat,p+f) for f in ("word","pdf")):
        raise MaterialUnavailable("Approved pair unavailable")
    storage=storage or PrivateStorage(secret())
    filled=any(parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection"))
    if not filled:
        return download(cat,storage,p+fmt,authorize,lambda key,raw:raw)
    word=download(cat,storage,p+"word",authorize,lambda key,raw:personalized_word(raw,teacher))
    if fmt=="word":
        return word
    if authorize(p+"pdf") is not True:
        raise PermissionError("PDF denied")
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter=convert
    pdf=converter(word,1)
    if not isinstance(pdf,bytes) or not pdf.startswith(b"%PDF-"):
        raise MaterialUnavailable("Conversion failed")
    return pdf
