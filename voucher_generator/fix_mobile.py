from pathlib import Path
from urllib.request import urlopen

CDN = "https://cdn.jsdelivr.net/npm/"
B = "bootstrap@5.3.7/dist/"
I = "bootstrap-icons@1.11.3/font/"

files = {
    B + "css/bootstrap.min.css": "bootstrap.min.css",
    B + "js/bootstrap.bundle.min.js": "bootstrap.bundle.min.js",
    I + "bootstrap-icons.min.css": "bootstrap-icons.min.css",
    I + "fonts/bootstrap-icons.woff2": "fonts/bootstrap-icons.woff2",
    I + "fonts/bootstrap-icons.woff": "fonts/bootstrap-icons.woff",
}

page = Path("templates/index.html")
html = page.read_text(encoding="utf-8")

for remote, local in files.items():
    target = Path("static/vendor") / local
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(urlopen(CDN + remote).read())
    html = html.replace(CDN + remote, "/static/vendor/" + local)

mobile_css = """
        /* mobile polish */
        @media (max-width: 576px) {
            body > .container { padding: 80px 12px 104px !important; }
            .voucher-card { padding: 24px 16px !important; border-radius: 22px; }
            .theme-toggle-btn { top: 18px; right: 16px; }
            .brand-header { font-size: 1.35rem; letter-spacing: 3px; }
            .section-title { margin-top: 24px; }
            .item-row { padding: 14px !important; }
            .form-control, .form-control-lg { font-size: 16px; padding: 11px 14px; min-height: 48px; }
            .item-row .row > .col-6 { display: flex; flex-direction: column; justify-content: flex-end; }
            .form-label-custom { font-size: 0.75rem; }
            .btn-add-item { min-height: 40px; }
            .btn-premium { min-height: 52px; }
            .voice-fab { right: 16px; bottom: calc(16px + env(safe-area-inset-bottom, 0px)); }
        }
"""

if "/* mobile polish */" not in html:
    html = html.replace("</style>", mobile_css + "    </style>", 1)

page.write_text(html, encoding="utf-8")
print("Done. Mobile UI fixed.")
