#!/usr/bin/env python3
"""Apply one accessible, persistent theme to generated academic HTML only."""
import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory

CSS = r"""
/* Shared academic palette; original layouts and academic content are preserved. */
:root, :root[data-theme="light"] {
  color-scheme: light;
  --acad-bg:#faf9f6; --acad-surface:#ffffff; --acad-text:#243447;
  --acad-heading:#102c3d; --acad-muted:#506275; --acad-link:#07666f;
  --acad-accent:#087f86; --acad-border:#dbe4e8; --acad-tint:#eaf4f3;
  --acad-gold:#916722; --acad-award-bg:#f7eedb; --acad-award-text:#745113;
  --acad-button:#076b73; --acad-on-button:#ffffff; --acad-blue:#345da5;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --acad-bg:#0f172a; --acad-surface:#1e293b; --acad-text:#e2e8f0;
  --acad-heading:#f1f5f9; --acad-muted:#b2c1d4; --acad-link:#5eead4;
  --acad-accent:#5eead4; --acad-border:#3a4b61; --acad-tint:#162637;
  --acad-gold:#e4be73; --acad-award-bg:#3d3422; --acad-award-text:#f1d799;
  --acad-button:#5eead4; --acad-on-button:#0f172a; --acad-blue:#9ebfff;
}
:root, :root[data-theme] {
  --paper:var(--acad-bg); --white:var(--acad-surface); --ink:var(--acad-text);
  --nav:var(--acad-heading); --muted:var(--acad-muted); --teal:var(--acad-accent);
  --teal-dark:var(--acad-link); --line:var(--acad-border); --tint:var(--acad-tint);
}
:root[data-theme] body {background:var(--acad-bg);color:var(--acad-text)}
:root[data-theme] a {color:var(--acad-link)}
:root[data-theme] h1,:root[data-theme] h2,:root[data-theme] h3 {color:var(--acad-heading)}
:root[data-theme] a:focus-visible,:root[data-theme] button:focus-visible,:root[data-theme] select:focus-visible,:root[data-theme] input:focus-visible {outline:3px solid var(--acad-gold);outline-offset:3px}
:root[data-theme] :is(small,.muted,.caption,.authors,.intro,.entry-meta,.field-label,.research-entry p) {color:var(--acad-muted)}
:root[data-theme] body>header:not(.site-header) {background:#102c3d;color:#f1f5f9;border-color:var(--acad-border)}
:root[data-theme] body>header:not(.site-header) :is(a, nav>a:first-child,h1,h2) {color:#eef6f5}
:root[data-theme] body>header:not(.site-header) a:hover {color:#5eead4}
:root[data-theme] .site-header {background:var(--acad-surface);border-color:var(--acad-border)}
:root[data-theme] .site-header .brand {color:var(--acad-heading)}
:root[data-theme] .site-header nav a {color:var(--acad-muted)}
:root[data-theme] .site-header nav a:hover {color:var(--acad-link)}
:root[data-theme] .site-header .nav-contact {color:var(--acad-link)}
:root[data-theme] .hero {background:linear-gradient(105deg,var(--acad-tint),var(--acad-bg) 75%);border-color:var(--acad-border)}
:root[data-theme] :is(.card,.portrait-card,.research-card,.report-card,.award,.highlight-card,.code-list article,.publication-metrics div,.updates-feed,.research-entry,.citation-preview) {background:var(--acad-surface);border-color:var(--acad-border)}
:root[data-theme] .research-card {border-top-color:var(--acad-accent)}
:root[data-theme] .award {border-top:3px solid var(--acad-gold)}
:root[data-theme] .award time {color:var(--acad-gold)}
:root[data-theme] .portrait {background:var(--acad-tint)}
:root[data-theme] .publication h3 a {color:var(--acad-heading)}
:root[data-theme] .publication h3 a:hover {color:var(--acad-link)}
:root[data-theme] :is(.methods span,.academic-resources,.reports-section,.subscribe-panel,.math,.note,.control-panel,.pub-tools) {background:var(--acad-tint);border-color:var(--acad-border);color:var(--acad-text)}
:root[data-theme] .methods span {color:var(--acad-link)}
:root[data-theme] .year-bar {background:var(--acad-border)}
:root[data-theme] .year-bar i {background:var(--acad-accent)}
:root[data-theme] :is(.primary,.btn:first-child) {background:var(--acad-button);color:var(--acad-on-button);border-color:var(--acad-button)}
:root[data-theme] .primary:hover {filter:brightness(.92);color:var(--acad-on-button)}
:root[data-theme] .secondary {color:var(--acad-link);border-color:var(--acad-link)}
:root[data-theme] :is(.btn,.feed-row button,.small-action,button.academic-theme-toggle,select,input[type="search"],input[type="url"],input[type="text"]) {background:var(--acad-surface);color:var(--acad-text);border-color:var(--acad-border)}
:root[data-theme] .btn:first-child {background:var(--acad-button);color:var(--acad-on-button)}
:root[data-theme] :is(.eyebrow,.control output,.state b:first-child,.stat:first-child strong) {color:var(--acad-link)}
:root[data-theme] .stat:nth-child(2) strong {color:var(--acad-blue)}
:root[data-theme] .stat {border-color:var(--acad-border)}
:root[data-theme] input[type="range"] {accent-color:var(--acad-accent)}
:root[data-theme] :is(pre,code) {background:var(--acad-tint);color:var(--acad-text);border-color:var(--acad-border)}
:root[data-theme] :is(.entry-kind,.kind) {background:var(--acad-tint);color:var(--acad-link);border-color:var(--acad-border)}
:root[data-theme] .contact-section {background:#102c3d;color:#eef6f5}
:root[data-theme] .contact-section :is(h2,h3) {color:#fff}
:root[data-theme] .contact-section a {color:#aee3de}
:root[data-theme] .contact-section .button {background:#eaf7f3;color:#102c3d;border-color:#eaf7f3}
:root[data-theme] :is(footer,.footer,hr) {border-color:var(--acad-border)}
/* Keep original plot and legend ink, line styles, and contrast on a white canvas. */
:root[data-theme] canvas:is(.plot,.diagram) {background:#fff;border-radius:6px}
:root[data-theme] .legend {background:#fff;color:#3e5264;border-radius:6px;padding:5px}
/* Jekyll report archive. */
:root[data-theme] .markdown-body {color:var(--acad-text);background:var(--acad-bg)}
:root[data-theme] .markdown-body :is(h1,h2,h3,h4,hr) {color:var(--acad-heading);border-color:var(--acad-border)}
:root[data-theme] .markdown-body a {color:var(--acad-link)}
:root[data-theme] .markdown-body table :is(th,td,tr) {background:var(--acad-surface);color:var(--acad-text);border-color:var(--acad-border)}
:root[data-theme] .markdown-body table tr:nth-child(2n) td {background:var(--acad-tint)}
:root[data-theme] .markdown-body blockquote {color:var(--acad-muted);border-color:var(--acad-border)}
:root[data-theme] .markdown-body :is(pre,code) {background:var(--acad-tint);color:var(--acad-text);border-color:var(--acad-border)}
:root[data-theme] .academic-theme-toolbar {display:flex;justify-content:flex-end;margin:0 0 14px}
:root[data-theme] button.academic-theme-toggle {width:auto;flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;white-space:nowrap;font:600 .82rem/1.4 system-ui,sans-serif;padding:7px 12px;border:1px solid var(--acad-border);border-radius:6px;cursor:pointer;color:var(--acad-link)}
:root[data-theme] button.academic-theme-toggle:hover {border-color:var(--acad-accent)}
:root[data-theme] body>header:not(.site-header) button.academic-theme-toggle {background:#1e394d;color:#e4f9f7;border-color:#577486}
:root[data-theme] #academic-site-visits:not([hidden]) {background:var(--acad-surface)!important;color:var(--acad-text)!important;border-color:var(--acad-border)!important}
@media print {
  :root[data-theme] {color-scheme:light;--acad-bg:#fff;--acad-surface:#fff;--acad-text:#111;--acad-heading:#111;--acad-muted:#333;--acad-link:#111;--acad-accent:#333;--acad-border:#ddd;--acad-tint:#f5f5f5;--acad-gold:#333;--acad-button:#fff;--acad-on-button:#111}
  :root[data-theme] :is(.academic-theme-toolbar,.academic-theme-toggle,#academic-site-visits) {display:none!important}
  :root[data-theme] :is(.hero,.contact-section) {background:#fff;color:#111}
  :root[data-theme] .contact-section :is(h2,h3,p,a,.contact-address) {color:#111}
}
"""
JS = r"""
(() => {
  'use strict';
  const key = 'academic-theme', root = document.documentElement;
  let mode = 'light', toggle;
  try { if (localStorage.getItem(key) === 'dark') mode = 'dark'; } catch (_) {}
  root.dataset.theme = mode;
  function apply(next, persist = false) {
    mode = next === 'dark' ? 'dark' : 'light';
    root.dataset.theme = mode;
    if (toggle) {
      toggle.textContent = mode === 'dark' ? 'Light mode' : 'Dark mode';
      toggle.setAttribute('aria-label', 'Switch to ' + (mode === 'dark' ? 'light' : 'dark') + ' mode');
      toggle.setAttribute('aria-pressed', String(mode === 'dark'));
    }
    if (persist) { try { localStorage.setItem(key, mode); } catch (_) {} }
  }
  function mount() {
    toggle = document.getElementById('theme-toggle');
    if (!toggle) {
      toggle = document.createElement('button');
      toggle.id = 'theme-toggle'; toggle.type = 'button';
      const nav = document.querySelector('header nav');
      if (nav) nav.appendChild(toggle);
      else {
        const toolbar = document.createElement('div');
        toolbar.className = 'academic-theme-toolbar';
        toolbar.appendChild(toggle);
        (document.querySelector('.markdown-body, main') || document.body).prepend(toolbar);
      }
    }
    toggle.classList.add('academic-theme-toggle');
    toggle.addEventListener('click', () => apply(mode === 'dark' ? 'light' : 'dark', true));
    apply(mode);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount, {once:true});
  else mount();
  window.addEventListener('storage', e => { if (e.key === key || e.key === null) apply(e.newValue); });
})();
"""
HEAD = '<link id="academic-theme-css" rel="stylesheet" href="/resources/academic-theme.css"><script id="academic-theme-js" src="/resources/academic-theme.js"></script>'
OLD_INIT = 'setupTheme();setupPublicationTools()'
NEW_INIT = 'setupPublicationTools()'


def install(root):
    root = Path(root)
    assets = root / 'resources'
    assets.mkdir(parents=True, exist_ok=True)
    (assets / 'academic-theme.css').write_text(CSS, encoding='utf-8')
    (assets / 'academic-theme.js').write_text(JS, encoding='utf-8')
    count = 0
    for page in sorted(root.rglob('*.html')):
        html = page.read_text(encoding='utf-8')
        if HEAD in html:
            count += 1
            continue
        if 'id="academic-theme-css"' in html or 'id="academic-theme-js"' in html:
            raise ValueError(f'Partial theme markup in {page}')
        if page == root / 'index.html' and 'id="theme-toggle"' in html:
            if html.count(OLD_INIT) != 1:
                raise ValueError('Homepage theme initializer changed; review to avoid duplicate handlers.')
            html = html.replace(OLD_INIT, NEW_INIT, 1)
        heads = list(re.finditer(r'</head\s*>', html, re.I))
        if heads:
            pos = heads[-1].start()
        else:
            # HTML permits omitted head tags. The legacy explainer index
            # has an implicit head ending after its inline stylesheet.
            styles = list(re.finditer(r'</style\s*>', html, re.I))
            titles = list(re.finditer(r'</title\s*>', html, re.I))
            if not (styles or titles):
                raise ValueError(f'No safe head insertion point in {page}')
            pos = max(m.end() for m in styles + titles)
        page.write_text(html[:pos] + HEAD + '\n' + html[pos:], encoding='utf-8')
        count += 1
    if not count:
        raise ValueError('No built HTML found')
    print(f'Shared academic theme installed in {count} HTML pages')


def self_test():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        home = '<html><head></head><body><button id="theme-toggle"></button><script>setupTheme();setupPublicationTools();</script></body></html>'
        report = '<html><head></head><body><a href="report.pdf">Report</a></body></html>'
        (root / 'index.html').write_text(home, encoding='utf-8')
        (root / 'report.html').write_text(report, encoding='utf-8')
        implicit = '<!doctype html><html><title>Explainers</title><style>body{color:black}</style><h1>Explainers</h1></html>'
        (root / 'implicit.html').write_text(implicit, encoding='utf-8')
        (root / 'report.pdf').write_bytes(b'%PDF-1.7\noriginal bytes')
        (root / 'rss.xml').write_text('<rss/>', encoding='utf-8')
        install(root)
        expected_home = home.replace(OLD_INIT, NEW_INIT).replace('</head>', HEAD + '\n</head>')
        expected_report = report.replace('</head>', HEAD + '\n</head>')
        install(root)
        assert (root / 'index.html').read_text() == expected_home
        assert (root / 'report.html').read_text() == expected_report
        assert (root / 'implicit.html').read_text() == implicit.replace('</style>', '</style>' + HEAD + '\n')
        assert (root / 'report.pdf').read_bytes() == b'%PDF-1.7\noriginal bytes'
        assert (root / 'rss.xml').read_text() == '<rss/>'
    print('Theme self-test passed: idempotent HTML injection; links, PDF and RSS preserved.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--site', default='_site')
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        install(args.site)
