from pathlib import Path
import re

from flask import Flask

from web.public_material_samples import bp


def test_gallery_public_and_only_watermarked_webp_examples():
    app = Flask(__name__)
    app.register_blueprint(bp)
    client = app.test_client()
    page = client.get("/contoh/transisi-tahun-1")
    assert page.status_code == 200
    images = re.findall(rb'<img[^>]+src="(/assets/contoh-transisi/[^"]+)"', page.data)
    assert len(images) == len(set(images)) == 21
    assert images[0].endswith(b"00-muka-depan.webp")
    assert [sum(b"-m%d-" % week in image for image in images) for week in range(1,5)] == [5]*4
    for name in images:
        result = client.get(name.decode())
        assert result.status_code == 200 and result.mimetype == "image/webp"
        assert result.data[:4] == b"RIFF" and result.data[8:12] == b"WEBP"
    for bad in ("source.pdf", "module.zip", "index.html", "01-m4-bm-01.webp"):
        assert client.get("/assets/contoh-transisi/" + bad).status_code == 404
    assert client.get("/assets/contoh-transisi/..%2findex.html").status_code == 404


def test_public_home_links_to_gallery():
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "index.html"
    assert 'href="/contoh/transisi-tahun-1"' in path.read_text()


def test_gallery_shows_two_rph_examples_above_worksheets():
    app = Flask(__name__)
    app.register_blueprint(bp)
    client = app.test_client()
    gallery = client.get("/contoh/transisi-tahun-1").data
    assert gallery.index(b'id="contoh-rph"') < gallery.index(b'id="minggu-0"')
    assert b'href="#contoh-rph"' in gallery
    assert b'133 RPH Word + 133 lembaran aktiviti murid' in gallery
    assert b'href="/transisi-tahun-1/beli">Buat Pembelian</a>' in gallery
    examples = re.findall(rb'<img[^>]+src="(/assets/contoh-bahan/[^"]+)"', gallery)
    assert examples == [b"/assets/contoh-bahan/transisi-corak-mei.webp",
                        b"/assets/contoh-bahan/transisi-gambar-taman.webp"]
    for name in examples:
        result = client.get(name.decode())
        assert result.status_code == 200 and result.mimetype == "image/webp"
        assert result.data[:4] == b"RIFF" and result.data[8:12] == b"WEBP"
