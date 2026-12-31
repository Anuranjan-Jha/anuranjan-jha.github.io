#!/usr/bin/env python3
"""Install site-wide privacy preferences and the opt-in GoatCounter widget."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MARKER = '<script id="academic-visitor-counter" src="/resources/visitor-counter.js?v=privacy-1" defer></script>'
REFERRER = '<meta name="referrer" content="no-referrer">'


def install(out: Path, code: str) -> int:
    code = code.strip().lower()
    if code and not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', code):
        print('Invalid GoatCounter site code; analytics disabled.', file=sys.stderr)
        code = ''
    if not out.is_dir():
        raise FileNotFoundError(out)
    changes = []
    for page in sorted(out.rglob('*.html')):
        if page.is_symlink():
            continue
        contents = page.read_text(encoding='utf-8')
        updated = contents
        # Insert the policy before scripts/images; implicit head on legacy pages is valid HTML.
        if not re.search(r'<meta\b[^>]*\bname\s*=\s*["\']referrer["\']', updated, re.I):
            match = re.search(r'<head(?:\s[^>]*)?>', updated, re.I) or re.search(r'<html(?:\s[^>]*)?>', updated, re.I)
            if match is None:
                raise ValueError(f'No safe referrer policy insertion point in {page}')
            updated = updated[:match.end()] + '\n' + REFERRER + updated[match.end():]
        legacy = '<script id="academic-visitor-counter" src="/resources/visitor-counter.js" defer></script>'
        if legacy in updated:
            updated = updated.replace(legacy, MARKER)
        if MARKER not in updated:
            match = re.search(r'</body\s*>', updated, re.I) or re.search(r'</html\s*>', updated, re.I)
            if match is None:
                raise ValueError(f'No safe privacy script insertion point in {page}')
            updated = updated[:match.start()] + MARKER + '\n' + updated[match.start():]
        if updated != contents:
            changes.append((page, updated))
    resources = out / 'resources'
    resources.mkdir(parents=True, exist_ok=True)
    template = (ROOT / 'visitor-counter.js').read_text(encoding='utf-8')
    assert template.count('__BASE__') == 1
    base = 'https://' + code + '.goatcounter.com' if code else ''
    (resources / 'visitor-counter.js').write_text(template.replace('__BASE__', json.dumps(base)), encoding='utf-8')
    for page, contents in changes:
        page.write_text(contents, encoding='utf-8')
    print(f'Privacy controls installed in {len(changes)} HTML pages; analytics is always opt-in.')
    return len(changes)


def self_test() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        pages = [out / name for name in ('index.html', 'publications/index.html', 'technical-reports/index.html', 'research-explainers/index.html')]
        originals = []
        for i, page in enumerate(pages):
            page.parent.mkdir(parents=True, exist_ok=True)
            original = '<html>' + ('<head></head><body>' if i != 3 else '<title>Explainers</title>') + '<a href="/reports/tr-001/WCL.pdf">Report</a>' + ('</body>' if i != 3 else '') + '</html>'
            page.write_text(original, encoding='utf-8')
            originals.append(original)
        pdf = out / 'cv.pdf'
        pdf.write_bytes(b'%PDF-test\x00\xff')
        assert install(out, '') == len(pages)
        assert 'const base = "";' in (out / 'resources/visitor-counter.js').read_text()
        assert install(out, 'test-site') == 0
        for page, original in zip(pages, originals):
            actual = page.read_text()
            assert actual.count(MARKER) == actual.count(REFERRER) == 1
            assert actual.replace(MARKER + '\n', '').replace('\n' + REFERRER, '') == original
        assert pdf.read_bytes() == b'%PDF-test\x00\xff'
        assert '/counter/TOTAL.json' in (out / 'resources/visitor-counter.js').read_text()
        node = shutil.which('node')
        if node:
            subprocess.run([node, str(ROOT / 'test_privacy_preferences.js'), str(out / 'resources/visitor-counter.js')], check=True)
        else:
            print('Node not available; JavaScript behavioural test skipped.')
        print('Privacy installer self-test passed: idempotence, preserved links and untouched PDF.')



def public_visits(out: Path, code: str) -> None:
    """Publish only aggregate data. Readers need no analytics connection."""
    from urllib.request import urlopen

    # Verified lower bound if both the saved and live totals are unavailable.
    total = 184
    sources = ['https://anuranjan-jha.github.io/resources/site-visits.json']
    code = code.strip().lower()
    if re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', code):
        sources.append(f'https://{code}.goatcounter.com/counter/TOTAL.json')
    for url in sources:
        try:
            with urlopen(url, timeout=10) as response:
                data = json.loads(response.read(4096))
            value = str(data['count'])
            if re.fullmatch(r'[0-9][0-9,.\s]*', value):
                total = max(total, int(re.sub(r'\D', '', value)))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print('Visit snapshot unavailable:', type(exc).__name__)
    (out / 'resources/site-visits.json').write_text(json.dumps({'count': total}))
    print('Public visit total:', total)
    badge = f'''<style>
#public-visits{{position:fixed;bottom:12px;right:12px;z-index:19;background:var(--acad-surface,#fff);color:var(--acad-text,#243449);border:1px solid var(--acad-border,#d6dce6);border-radius:8px;padding:7px 11px;font:12px/1.4 system-ui,sans-serif;box-shadow:0 2px 10px #0001}}
body:has(#academic-site-visits:not([hidden])) #public-visits{{display:none}}
@media(max-width:640px){{#public-visits{{position:static;margin:12px auto;width:max-content;max-width:95%}}}}
@media print{{#public-visits{{display:none}}}}
</style><aside id="public-visits" aria-label="Recorded website visits" title="Recorded visits as of the latest available site build. Only opt-in visits are counted.">Site visits: <strong>{total:,}</strong></aside>'''
    for page in out.rglob('*.html'):
        if page.is_symlink():
            continue
        html = page.read_text(encoding='utf-8')
        if MARKER in html and 'id="public-visits"' not in html:
            html = html.replace(MARKER, badge + MARKER, 1)
            html = html.replace('and lets the site display its overall recorded visits.',
                                'and refreshes the total live. Everyone can see the saved total without enabling analytics.')
            page.write_text(html, encoding='utf-8')


if __name__ == '__main__':
    if '--self-test' in sys.argv:
        self_test()
    else:
        install(Path('_site'), os.environ.get('GOATCOUNTER_SITE', ''))
        public_visits(Path('_site'), os.environ.get('GOATCOUNTER_SITE', ''))
