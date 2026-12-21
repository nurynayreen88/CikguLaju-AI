"""Server-rendered limited owner workspace using the existing CikguLaju shell.

The ordinary frontend must not initialize its legacy APIs with a D1 account.
Render only the native layout, original guide, manifest metadata and verified
account context. No legacy scripts/forms, admin or paid download endpoints.
"""
from html import escape
import json
import re
from web_v1_backup_owner_catalogue import render_catalogue

MENU = (
    ("/menu/profil", "👤 Profil & Akses"),
    ("/menu/panduan", "📖 Panduan"),
    (None, "⚡ RPH Pantas"),
    ("/menu/sediakan-rph", "📘 Sediakan RPH"),
    ("/menu/set-zip-rph", "📦 Set ZIP RPH"),
    (None, "📅 RPT 2027"),
    (None, "💳 Bayaran & Status"),
    (None, "📚 Dokumen Kurikulum"),
    (None, "🗓️ Kalendar Akademik"),
    (None, "💬 Chat Admin"),
    (None, "🛠️ Pusat Admin"),
    (None, "🗂️ e-RPH Saya"),
    (None, "📊 Rekod PBD"),
)
GUIDE_START = '<section id="view-guide" class="app-view" aria-labelledby="view-guide-heading">'
GUIDE_END = '</section>\n</div>\n</div>\n</section><footer'
PACK_ROW = re.compile(r'\[(?:"[^"\r\n]*"|[0-9]+)(?:,\s*(?:"[^"\r\n]*"|[0-9]+)){4}\]')

def _guide(page):
    start=page.index(GUIDE_START)
    end=page.index(GUIDE_END,start)+len("</section>")
    raw=page[start:end]
    # Guide is original checked-in text. Replace every existing action with
    # an inert label, even if a future guide adds an unported link.
    guide=re.sub(r"<a\b[^>]*>.*?</a>",'<span class="notice" aria-disabled="true">Belum diaktifkan dalam sesi sandaran</span>',raw,flags=re.S|re.I)
    if re.search(r"<(?:script|iframe|form|input|button|object|embed|style|link|meta|a\b)|\bon\w+\s*=|\bhref\s*=",guide,re.I):
        raise ValueError("unexpected guide controls")
    return guide

def _catalog(page):
    # These are the actual public preview catalogue's literal rows. A dynamic
    # spread or future source format is not guessed. Label the list as partial,
    # not a verified availability or download catalogue.
    rows=[]
    for name in ("packs","khasPacks"):
        marker="const "+name+" = ["
        start=page.index(marker)+len(marker)
        stop=page.index("];",start)
        for matched in PACK_ROW.findall(page[start:stop]):
            row=json.loads(matched)
            if (len(row)!=5 or row[0] not in ("KSSR","KP2027")
                    or type(row[1]) not in (int,str) or type(row[2]) is not str
                    or type(row[3]) is not str or type(row[4]) is not int or not 1<=row[4]<=10000):
                raise ValueError("unexpected catalogue metadata")
            rows.append(row)
    if not rows:raise ValueError("catalogue unavailable")
    result=[]
    for curriculum,year,subject,variant,count in rows:
        label=f"Tahun {year}" if type(year) is int else (variant or "Gabungan")
        name=subject+(" · "+variant if variant and type(year) is int else "")
        result.append("<tr><td>"+escape(curriculum)+"</td><td>"+escape(label)+"</td><td>"+escape(name)+"</td><td>"+str(count)+"</td><td>Belum diaktifkan</td></tr>")
    return ('<section class="app-view"><h2>Set ZIP RPH</h2><p>Senarai sebahagian set daripada katalog sedia ada. '
            'Paparan metadata sahaja; ketersediaan fail dan kuota ZIP melalui sandaran belum disahkan.</p>'
            '<div style="overflow-x:auto"><table><thead><tr><th>Kurikulum</th><th>Tahun</th><th>Subjek</th>'
            '<th>RPH Word</th><th>Muat turun</th></tr></thead><tbody>'+"".join(result)+'</tbody></table></div></section>')

def render_workspace(page,context,csrf,path,logout,rph_query=None,individual_csrf=None):
    if not isinstance(context,dict) or context.get("account_context_verified") is not True:
        raise ValueError("verified context required")
    # Use the original native shell styles, not the original page scripts.
    head=page[page.index("<head>"):page.index("</head>")]
    styles=re.findall(r"<style>(.*?)</style>",head,re.S)
    if not styles or not any(".app-shell" in s for s in styles):
        raise ValueError("native layout unavailable")
    selected=path if path in ("/menu/profil","/menu/set-zip-rph","/menu/panduan","/menu/sediakan-rph") else "/menu/panduan"
    nav=[]
    for url,title in MENU:
        if url is None:
            nav.append('<button class="sidebar-tab" type="button" disabled aria-disabled="true">'+escape(title)+' <small>Belum tersedia</small></button>')
        else:
            active=' is-active" aria-current="page' if url==selected else ''
            nav.append('<a class="sidebar-tab'+active+'" href="'+url+'">'+escape(title)+'</a>')
    rakan={True:"Disahkan",False:"Tiada rekod aktif",None:"Belum dapat disahkan"}[context["rakan_pembangun"]]
    sub={True:"Aktif",False:"Tiada langganan aktif",None:"Belum dapat disahkan"}[context["subscription_active"]]
    trial=context["free_remaining"] if context["free_remaining"] is not None else "Belum dapat disahkan"
    detail=('<section class="app-view"><h2>Profil &amp; Akses</h2><dl><dt>Rakan Pembangun</dt><dd>'+rakan+
            '</dd><dt>Langganan</dt><dd>'+sub+'</dd><dt>Baki percubaan</dt><dd>'+escape(str(trial))+
            '</dd><dt>Had ZIP</dt><dd>Belum disahkan</dd></dl><p>Maklumat ini ialah rekod yang disahkan daripada sistem sandaran. '
            'Akses muat turun, sunting profil dan operasi berbayar belum disambungkan.</p></section>')
    content=detail if selected=="/menu/profil" else _catalog(page) if selected=="/menu/set-zip-rph" else render_catalogue(rph_query,individual_csrf=individual_csrf) if selected=="/menu/sediakan-rph" else _guide(page)
    return ('<!doctype html><html lang="ms"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Ruang Guru | CikguLaju</title><link rel="icon" href="/assets/cikgulaju-logo.svg">'
            +"".join("<style>"+style+"</style>" for style in styles)
            +'<style>.sidebar-tab:disabled{opacity:.55;cursor:not-allowed}.sidebar-tab small{display:block;font-size:.72rem}'
            'dt{font-weight:700}dd{margin:0 0 .8rem}table{border-collapse:collapse;width:100%}th,td{padding:.7rem;text-align:left;border-bottom:1px solid #d5e8e0}</style>'
            '</head><body><div class="wrap"><div class="header"><img src="/assets/cikgulaju-logo.svg" width="40" height="40" alt="">CikguLaju</div>'
            '<section id="workspace" class="panel"><div class="app-shell"><aside class="app-sidebar" aria-label="Navigasi CikguLaju Web">'
            '<div class="sidebar-brand"><div class="sidebar-teacher"><strong>Cikgu</strong><span>Ruang Guru</span></div></div>'
            '<nav class="sidebar-menu" aria-label="Menu utama">'+"".join(nav)+'</nav>'
            '<form method="post" action="'+escape(logout,quote=True)+'"><input type="hidden" name="csrf" value="'+escape(csrf,quote=True)+'">'
            '<button class="sidebar-logout" type="submit">Log keluar sesi sandaran</button></form></aside><div class="app-main">'
            '<aside id="backup-owner-main-status" class="notice" role="status"><strong>Sesi sandaran pemilik disahkan</strong>'
            '<p>Ruang Guru CikguLaju · Ujian akses pemilik. Panduan, profil akses (baca sahaja), Sediakan RPH dan katalog ZIP boleh dilihat. '
            +('Menu lain belum diaktifkan. Hanya salinan Word PdP 001 Bright Minds ditawarkan kepada pemilik dalam ujian Rakan; tiada jualan baharu.</p></aside>' if individual_csrf else 'Menu lain belum diaktifkan; tiada muat turun atau bayaran dibuat melalui sesi ini.</p></aside>')
            +content+'</div></div></section><footer class="foot">CikguLaju AI · Web</footer></div></body></html>')
