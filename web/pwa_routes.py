"""Public install metadata only. Never cache account pages or downloads."""
from pathlib import Path

from flask import Blueprint, jsonify, send_file

bp = Blueprint("cikgulaju_pwa", __name__)
DIRECTORY = Path(__file__).resolve().parents[1] / "web_v1_static_preview"
ICON_SIZES = (180, 192, 512)


@bp.get("/app.webmanifest")
def manifest():
    data = {
        "id": "/",
        "name": "CikguLaju AI",
        "short_name": "CikguLaju",
        "description": "RPH, bahan PdP dan urusan kelas CikguLaju.",
        "lang": "ms-MY",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "theme_color": "#0c7669",
        "background_color": "#f5f8f7",
        "icons": [
            {"src": f"/assets/app-icon-{size}.png", "sizes": f"{size}x{size}",
             "type": "image/png", "purpose": "any"}
            for size in (192, 512)
        ],
    }
    response = jsonify(data)
    response.mimetype = "application/manifest+json"
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@bp.get("/assets/app-icon-180.png")
@bp.get("/assets/app-icon-192.png")
@bp.get("/assets/app-icon-512.png")
def app_icon():
    from flask import request
    name = request.path.rsplit("/", 1)[-1]
    return send_file(DIRECTORY / name, mimetype="image/png", conditional=True, max_age=3600)


@bp.get("/app-preview")
def app_preview():
    """Opt-in install instructions; no changes to account or payment flows."""
    response = send_file(DIRECTORY / "app-preview.html", mimetype="text/html", conditional=False)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; manifest-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response


@bp.get("/assets/cikgulaju-install.js")
def app_install_script():
    response = send_file(DIRECTORY / "cikgulaju-install.js", mimetype="text/javascript", conditional=True, max_age=300)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
