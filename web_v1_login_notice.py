"""A reversible, same-site login banner; never issues or accepts credentials."""
import os
from pathlib import Path

from flask import request, send_file

NOTICE = """<aside id="cl-login-info" aria-label="Makluman log masuk">
  <button id="cl-login-info-open" type="button" aria-haspopup="dialog">Makluman log masuk</button>
  <dialog id="cl-login-info-dialog" aria-labelledby="cl-login-info-title" aria-describedby="cl-login-info-copy">
    <h2 id="cl-login-info-title">Makluman log masuk CikguLaju</h2>
    <p id="cl-login-info-copy">__COPY__</p>
    <div class="cl-login-info-actions">__CONTINUE__
      <form method="dialog"><button type="submit" autofocus>Tutup</button></form>
    </div>
  </dialog>
  <noscript><p>__COPY__</p>__CONTINUE__</noscript>
</aside>
<style>
#cl-login-info{margin:10px 0}
#cl-login-info-open{min-height:44px;background:#eaf6ee;color:#144d40;border:1px solid #b4d7c9;border-radius:9px;padding:8px 12px;font:inherit;text-decoration:underline}
#cl-login-info-dialog{max-width:27rem;width:calc(100% - 2rem);max-height:calc(100% - 2rem);box-sizing:border-box;padding:1.25rem;border:1px solid #c6ded4;border-radius:16px;color:#143d34;background:#fff;box-shadow:0 12px 36px #142e2933;text-align:left;overflow:auto}
#cl-login-info-dialog::backdrop{background:#14241dcc}
#cl-login-info-dialog h2{margin:0;font-size:1.24rem}
#cl-login-info-copy{margin:12px 0 16px;line-height:1.55}
.cl-login-info-actions{display:flex;flex-wrap:wrap;gap:9px;align-items:center}
.cl-login-info-actions form{margin:0}
.cl-login-info-actions a,.cl-login-info-actions button{min-height:44px;box-sizing:border-box;display:inline-flex;align-items:center;border-radius:8px;padding:8px 12px;font:inherit;border:1px solid #d2e4dc}
.cl-login-info-actions a{background:#086753;color:#fff;text-decoration:none;font-weight:750}
.cl-login-info-actions button{background:#fff;color:#145144}
#cl-login-info :focus-visible{outline:3px solid #0b6b57;outline-offset:3px}
</style>
"""
WAIT = 'Log masuk biasa sedang terganggu. Anda tidak perlu daftar semula atau menukar kata laluan sekarang.'
READY = 'Gunakan e-mel akaun sedia ada di ruang log masuk yang baharu. Anda kekal di laman CikguLaju yang sama.'
CONTINUE = '<a id="cl-login-alternative" href="/log-masuk-semula">Ke ruang log masuk baharu</a>'
ASSET = '<script src="/assets/login-notice.js?v=20261220" defer></script>'


def install_login_notice(app, login_marker):
    path = Path(__file__).resolve().parent / 'web_v1_static_preview' / 'login-notice.js'

    @app.get('/assets/login-notice.js')
    def login_notice_script():
        response = send_file(path, mimetype='application/javascript', max_age=300, conditional=True)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.after_request
    def inject_login_notice(response):
        # Off by default; this flag controls only messaging, not auth/session logic.
        if os.environ.get('CIKGULAJU_LOGIN_NOTICE') != '1' or (
            request.path != '/' and request.endpoint != 'web_menu_page'
        ) or response.status_code != 200 or response.mimetype != 'text/html':
            return response
        response.direct_passthrough = False
        page = response.get_data(as_text=True)
        if login_marker not in page or '</body>' not in page or 'id="cl-login-info"' in page:
            return response
        # No credential form or link until the real same-origin backend explicitly
        # signals readiness and the exact GET route is registered on this app.
        active = app.extensions.get('cikgulaju_recovery_ready') is True and any(
            rule.rule == '/log-masuk-semula' and 'GET' in rule.methods
            and rule.endpoint == 'cikgulaju_recovery_form'
            for rule in app.url_map.iter_rules()
        )
        notice = NOTICE.replace('__COPY__', READY if active else WAIT).replace('__CONTINUE__', CONTINUE if active else '')
        page = page.replace(login_marker, notice + login_marker, 1)
        response.set_data(page.replace('</body>', ASSET+'</body>', 1))
        response.headers['Cache-Control'] = 'no-store, private'
        return response
