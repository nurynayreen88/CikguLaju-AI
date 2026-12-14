"""Public, watermarked preview images separate from protected lesson files."""
from pathlib import Path

from flask import Blueprint, abort, send_file

bp = Blueprint("public_material_samples", __name__)
ASSET_DIR = Path(__file__).resolve().parents[1] / "web_v1_static_preview"

# Only these flattened, watermarked promotional images are public.
_PUBLIC_MATERIAL_SAMPLES = {
    "rph-english-tahun-2": "rph-english-tahun-2-contoh.webp",
    "transisi-corak-mei": "transisi-corak-mei-contoh.webp",
    "transisi-gambar-taman": "transisi-gambar-taman-contoh.webp",
}


@bp.get("/assets/contoh-bahan/<sample>.webp")
def public_material_sample(sample):
    filename = _PUBLIC_MATERIAL_SAMPLES.get(sample)
    if filename is None:
        abort(404)
    response = send_file(ASSET_DIR / filename, mimetype="image/webp",
                         conditional=True, max_age=3600)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
