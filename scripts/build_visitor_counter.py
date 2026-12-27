#!/usr/bin/env python3
"""Inject an opt-out-respecting GoatCounter widget into every deployed HTML page."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

MARKER = '<script id="academic-visitor-counter" src="/resources/visitor-counter.js" defer></script>'
JS = r'''
(() => {
  'use strict';
  const base = __BASE__;
  if (location.hostname !== 'anuranjan-jha.github.io' ||
      navigator.doNotTrack === '1' || window.doNotTrack === '1' ||
      navigator.globalPrivacyControl === true) return;
  const path = location.pathname.replace(/\/index\.html$/, '/');
  const pixel = new Image(1, 1);
  pixel.alt = '';
  pixel.hidden = true;
  pixel.referrerPolicy = 'no-referrer';
  pixel.src = base + '/count?p=' + encodeURIComponent(path);
  document.body.appendChild(pixel);

  const box = document.createElement('aside');
  box.id = 'academic-site-visits';
  box.hidden = true;
  box.setAttribute('aria-label', 'Recorded website visits');
  const label = document.createElement('span');
  label.textContent = 'Site visits: ';
  const number = document.createElement('strong');
  box.append(label, number);
  box.title = 'Aggregate recorded visits since analytics activation; not unique people. Counts may be delayed.';
  const style = document.createElement('style');
  style.textContent = '#academic-site-visits:not([hidden]){position:fixed;bottom:12px;right:12px;z-index:20;background:#fff;color:#243449;border:1px solid #d6dce6;border-radius:8px;padding:7px 11px;font:12px/1.4 system-ui,sans-serif;box-shadow:0 2px 10px #0001} @media(max-width:640px){#academic-site-visits:not([hidden]){position:static;margin:12px auto;width:max-content;max-width:95%;box-shadow:none}} @media print{#academic-site-visits{display:none!important}}';
  document.head.appendChild(style);
  document.body.appendChild(box);
  async function refresh() {
    try {
      const r = await fetch(base + '/counter/TOTAL.json', {
        credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store'
      });
      if (!r.ok) return;
      const result = await r.json();
      const count = String(result.count ?? '');
      if (!/^\d[\d,.\s]*$/.test(count) || count.length > 32) return;
      number.textContent = count;
      box.hidden = false;
    } catch (_) { /* Keep the page working if analytics is unavailable. */ }
  }
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 15 * 60 * 1000);
})();
'''.lstrip()


def install(out: Path, code: str) -> int:
    code = code.strip().lower()
    if not code:
        print('GoatCounter is not configured; no analytics was added.')
        return 0
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', code):
        print('Invalid GoatCounter site code; no analytics was added.', file=sys.stderr)
        return 0
    if not out.is_dir():
        raise FileNotFoundError(out)
    changes = []
    for page in sorted(out.rglob('*.html')):
        if page.is_symlink():
            continue
        contents = page.read_text(encoding='utf-8')
        if MARKER in contents:
            continue
        match = re.search(r'</body\s*>', contents, re.I) or re.search(r'</html\s*>', contents, re.I)
        if match is None:
            print(f'Skipping HTML without a closing body or html tag: {page}', file=sys.stderr)
            continue
        changes.append((page, contents[:match.start()] + MARKER + '\n' + contents[match.start():]))
    resources = out / 'resources'
    resources.mkdir(parents=True, exist_ok=True)
    (resources / 'visitor-counter.js').write_text(JS.replace('__BASE__', json.dumps('https://' + code + '.goatcounter.com')), encoding='utf-8')
    for page, contents in changes:
        page.write_text(contents, encoding='utf-8')
    print(f'GoatCounter installed in {len(changes)} HTML pages.')
    return len(changes)


def self_test() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        pages = [out / name for name in ('index.html', 'publications/index.html', 'technical-reports/index.html', 'research-explainers/index.html')]
        originals = []
        for i, page in enumerate(pages):
            page.parent.mkdir(parents=True, exist_ok=True)
            original = '<html><head></head><body><a href="/reports/tr-001/WCL.pdf">Report</a>' + ('</body>' if i != 3 else '') + '</html>'
            page.write_text(original, encoding='utf-8')
            originals.append(original)
        pdf = out / 'cv.pdf'
        pdf.write_bytes(b'%PDF-test\x00\xff')
        assert install(out, '') == 0
        assert [p.read_text() for p in pages] == originals
        assert install(out, 'test-site') == len(pages)
        for page, original in zip(pages, originals):
            actual = page.read_text()
            assert actual.count(MARKER) == 1
            assert actual.replace(MARKER + '\n', '') == original
        assert pdf.read_bytes() == b'%PDF-test\x00\xff'
        assert install(out, 'test-site') == 0
        assert '/counter/TOTAL.json' in (out / 'resources/visitor-counter.js').read_text()
        print('Visitor-counter self-test passed.')


if __name__ == '__main__':
    if '--self-test' in sys.argv:
        self_test()
    else:
        install(Path('_site'), os.environ.get('GOATCOUNTER_SITE', ''))
