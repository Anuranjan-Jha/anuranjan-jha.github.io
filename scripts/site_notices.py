"""Publish editable notices and a compact rights footer on generated HTML only."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
import shutil

NOTICE_FILES = ("disclaimer.html", "privacy.html")
ROOT = Path(__file__).resolve().parent.parent
MARKER = 'id="site-rights-notice"'


def publish_notices(out):
    """Copy the source pages unchanged before the canonical sitemap is built."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name in NOTICE_FILES:
        shutil.copyfile(ROOT / name, out / name)
    return NOTICE_FILES


def add_rights_footers(out):
    """Preserve existing footers and insert the notice once, including future pages."""
    out = Path(out)
    year = datetime.now(timezone(timedelta(hours=5, minutes=30))).year
    links = ('Code reuse follows each repository or file license. '
             '<a href="/disclaimer.html">Disclaimer &amp; licensing</a> · '
             '<a href="/privacy.html">Privacy</a> · '
             '<a href="/privacy.html#preferences">Privacy preferences</a> · '
             '<a href="mailto:anuranjan055@gmail.com">Contact / takedown</a>')
    count = 0
    for page in sorted(out.rglob("*.html")):
        if page.is_symlink():
            continue
        html = page.read_text(encoding="utf-8")
        if MARKER in html:
            continue
        homepage = page == out / "index.html" and 'id="year"' in html
        rights = "" if homepage else f"© {year} Anuranjan Jha · Original text and notes, unless otherwise indicated. "
        block = f'<p {MARKER} class="site-rights-notice">{rights}{links}</p>'
        footers = list(re.finditer(r"</footer\s*>", html, re.I))
        if footers:
            pos = footers[-1].start()
            # Keep the homepage's existing width-constrained footer wrapper.
            if homepage and html[:pos].endswith("</div>"):
                pos -= len("</div>")
            html = html[:pos] + block + html[pos:]
        else:
            end = re.search(r"</body\s*>", html, re.I) or re.search(r"</html\s*>", html, re.I)
            if end is None:
                raise ValueError(f"No safe footer insertion point: {page}")
            html = html[:end.start()] + "<footer>" + block + "</footer>" + html[end.start():]
        page.write_text(html, encoding="utf-8")
        count += 1
    print(f"Rights and privacy footer added to {count} HTML pages.")
