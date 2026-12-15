"""Make launcher files from the owner-provided logo already used on the site."""
from pathlib import Path
from io import BytesIO
from base64 import b64decode
from xml.etree import ElementTree
from PIL import Image

folder = Path(__file__).resolve().parents[1] / "web_v1_static_preview"
root = ElementTree.parse(folder / "cikgulaju-logo.svg")
original = next(root.iter("{http://www.w3.org/2000/svg}image")).attrib["href"]
assert original.startswith("data:image/webp;base64,")
logo = Image.open(BytesIO(b64decode(original.split(",", 1)[1], validate=True))).convert("RGBA")
for size in (180, 192, 512):
    span = round(size * 0.86)
    mark = logo.resize((span, span), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), "#f5f8f7")
    canvas.alpha_composite(mark, ((size-span)//2, (size-span)//2))
    canvas.convert("RGB").save(folder / f"app-icon-{size}.png", optimize=True)
