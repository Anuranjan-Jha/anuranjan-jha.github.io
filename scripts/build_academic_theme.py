#!/usr/bin/env python3
"""Apply one accessible, persistent theme to generated academic HTML only."""
import argparse
from hashlib import sha256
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
:root[data-theme] button.academic-theme-toggle {width:auto;flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;gap:6px;white-space:nowrap;font:600 .82rem/1.4 system-ui,sans-serif;padding:7px 12px;border:1px solid var(--acad-border);border-radius:6px;cursor:pointer;color:var(--acad-link)}
:root[data-theme] button.academic-theme-toggle:hover {border-color:var(--acad-accent)}
:root[data-theme] .academic-theme-toggle .theme-icon {font:500 1.18rem/1 system-ui,sans-serif;flex:none}
:root[data-theme] .academic-theme-toggle .theme-name {line-height:1.2}
:root[data-theme] body>header:not(.site-header) button.academic-theme-toggle {background:#1e394d;color:#e4f9f7;border-color:#577486}
:root[data-theme] #academic-site-visits:not([hidden]) {background:var(--acad-surface)!important;color:var(--acad-text)!important;border-color:var(--acad-border)!important}

/* Responsive presentation only. Desktop navigation and document links are retained. */
:root[data-theme] .academic-nav-links {display:contents}
:root[data-theme] button.academic-mobile-menu {display:none}
@media screen and (max-width:820px) {
  :root[data-theme] {scroll-padding-top:78px}
  :root[data-theme] body {overflow-wrap:anywhere}
  :root[data-theme] :is(main,.wrap,.hero-grid,.details-grid,.research-grid,.publication,.report-card,.updates-grid,.section-head,.grid,.sim,.result,.control-panel,.subscribe-panel,.update-controls) {min-width:0}
  :root[data-theme] .site-header .header-inner {position:relative;display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:60px;padding:8px 14px}
  :root[data-theme] .site-header .brand {font-size:clamp(.95rem,3.8vw,1.16rem);min-width:0;white-space:normal;line-height:1.2}
  :root[data-theme] .site-header .brand span {margin-right:6px}
  :root[data-theme] .site-header nav.academic-mobile-nav {padding:0;flex-wrap:nowrap;overflow:visible;gap:6px;flex:0 0 auto;margin-left:auto}
  :root[data-theme] body>header:not(.site-header) {position:relative;padding:8px 14px;z-index:20}
  :root[data-theme] body>header:not(.site-header) nav.academic-mobile-nav {padding:0;display:flex;align-items:center;flex-wrap:nowrap;gap:6px;min-height:44px}
  :root[data-theme] body>header:not(.site-header) nav.academic-mobile-nav>a:first-child {margin-right:auto;min-width:0;font-size:clamp(.95rem,3.8vw,1.12rem);font-weight:700;line-height:1.2;white-space:normal}
  :root[data-theme] nav.academic-mobile-nav .academic-nav-links {display:none}
  :root[data-theme] nav.academic-mobile-nav.is-open .academic-nav-links {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px;position:absolute;z-index:35;top:100%;left:0;right:0;padding:10px 14px;background:var(--acad-surface);border:1px solid var(--acad-border);box-shadow:0 10px 20px #0002;max-height:65vh;overflow-y:auto;overscroll-behavior:contain}
  :root[data-theme] nav.academic-mobile-nav .academic-nav-links>a {display:flex;align-items:center;min-height:44px;padding:8px 11px;border-radius:5px;text-decoration:none;font-size:.88rem;font-weight:600;color:var(--acad-link);white-space:normal;line-height:1.35}
  :root[data-theme] nav.academic-mobile-nav .academic-nav-links>a:hover {background:var(--acad-tint);color:var(--acad-link)}
  :root[data-theme] button.academic-mobile-menu,:root[data-theme] button.academic-theme-toggle {display:inline-flex;align-items:center;justify-content:center;width:auto;flex:0 0 auto;min-height:44px;white-space:nowrap;font:650 .76rem/1.2 system-ui,sans-serif;padding:8px 10px;border:1px solid var(--acad-border);border-radius:6px;background:var(--acad-surface);color:var(--acad-link);cursor:pointer}
  :root[data-theme] button.academic-theme-toggle {min-width:44px;padding:8px}
  :root[data-theme] .academic-theme-toggle .theme-name {display:none}
  :root[data-theme] body>header:not(.site-header) button.academic-mobile-menu,:root[data-theme] body>header:not(.site-header) button.academic-theme-toggle {background:#1e394d;color:#e4f9f7;border-color:#577486}
  :root[data-theme] :is(button,input:not([type="range"]):not([type="checkbox"]):not([type="radio"]),select) {max-width:100%;min-height:44px}
  :root[data-theme] :is(input[type="search"],input[type="text"],input[type="url"],select) {font-size:16px}
  :root[data-theme] input[type="range"] {min-height:44px}
  :root[data-theme] :is(.button,.btn,.small-action,.citation-copy,.item-links a) {min-height:40px;display:inline-flex;align-items:center;white-space:normal;max-width:100%}
  :root[data-theme] :is(.item-links,.profiles,.contact-links,.resource-links,.hero-actions,.links) {gap:6px 12px;flex-wrap:wrap}
  :root[data-theme] :is(pre,.math,.citation-preview,.markdown-body table) {max-width:100%;overflow-x:auto;overscroll-behavior-x:contain;-webkit-overflow-scrolling:touch}
  :root[data-theme] :is(img,video,canvas) {max-width:100%}
  :root[data-theme] .markdown-body {box-sizing:border-box;max-width:100%;padding-inline:14px}
  :root[data-theme] .markdown-body table {display:block;width:100%;overflow-x:auto}
  :root[data-theme] .markdown-body table th,:root[data-theme] .markdown-body table td {min-width:5.25rem}
  :root[data-theme] .markdown-body table td:nth-child(2),:root[data-theme] .markdown-body table th:nth-child(2) {min-width:13rem}
  :root[data-theme] #academic-site-visits:not([hidden]) {position:static!important;margin:12px auto!important;width:max-content;max-width:95%;box-shadow:none}
  :root[data-theme] .research-entry {padding:17px 12px}
  :root[data-theme] .research-entry[data-category="Award"] .entry-kind {background:var(--acad-award-bg);color:var(--acad-award-text)}
  :root[data-theme] .research-entry[data-category="Technical report"] .entry-kind {background:var(--acad-tint);color:var(--acad-blue)}
  :root[data-theme] .control-panel {border-color:var(--acad-border)}
  :root[data-theme] .control label {flex-wrap:wrap}
}
@media screen and (max-width:600px) {
  :root[data-theme] body>header:not(.site-header)+main {padding-inline:clamp(13px,4vw,22px)}
  :root[data-theme] .site-header~main .wrap {padding-inline:16px}
  :root[data-theme] #home h1 {font-size:clamp(2.4rem,10vw,3.4rem);line-height:1.08}
  :root[data-theme] #home .hero-actions {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  :root[data-theme] #home .hero-actions .button {justify-content:center;text-align:center;padding:10px 8px;line-height:1.35;min-height:44px}
  :root[data-theme] .publication {grid-template-columns:minmax(0,1fr);gap:8px;padding-block:18px}
  :root[data-theme] .publication h3 {font-size:1.06rem;line-height:1.5}
  :root[data-theme] .publication .pub-year {font-size:1.3rem}
  :root[data-theme] .pub-filter-grid,.update-controls {grid-template-columns:minmax(0,1fr)}
  :root[data-theme] .feed-row {flex-direction:column}
  :root[data-theme] .feed-row button {width:100%}
  :root[data-theme] :is(.grid,.sim) {grid-template-columns:minmax(0,1fr)}
  :root[data-theme] .card:not(.sim) {padding:14px}
  :root[data-theme] .sim .result {padding:12px}
  :root[data-theme] .sim .stats {grid-template-columns:repeat(2,minmax(0,1fr))}
  :root[data-theme] .sim .stats .stat:last-child {grid-column:1/-1}
  :root[data-theme] .sim .legend {justify-content:flex-start;gap:8px;padding:8px}
  :root[data-theme] .academic-theme-toolbar {margin-bottom:10px}
}
@media screen and (max-width:360px) {
  :root[data-theme] .site-header .header-inner {padding-inline:10px;gap:4px}
  :root[data-theme] body>header:not(.site-header) {padding-inline:10px}
  :root[data-theme] button.academic-mobile-menu,:root[data-theme] button.academic-theme-toggle {padding-inline:8px}
  :root[data-theme] :is(.timeline li,.news-list li) {grid-template-columns:minmax(0,1fr);gap:4px}
  :root[data-theme] .publication-metrics div {padding:7px}
}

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
  let mode = 'light', toggle, themeIcon, themeName;
  try { if (localStorage.getItem(key) === 'dark') mode = 'dark'; } catch (_) {}
  root.dataset.theme = mode;
  function apply(next, persist = false) {
    mode = next === 'dark' ? 'dark' : 'light';
    root.dataset.theme = mode;
    if (toggle) {
      // Show the icon and label for the mode activated by the next click.
      themeIcon.textContent = mode === 'dark' ? '☼' : '☾';
      themeName.textContent = mode === 'dark' ? 'Light' : 'Dark';
      const action = 'Switch to ' + (mode === 'dark' ? 'light' : 'dark') + ' mode';
      toggle.setAttribute('aria-label', action);
      toggle.title = action;
      toggle.setAttribute('aria-pressed', String(mode === 'dark'));
    }
    if (persist) { try { localStorage.setItem(key, mode); } catch (_) {} }
  }
  function setupMobileNavigation() {
    const nav = document.querySelector('header nav');
    if (!nav || nav.classList.contains('academic-mobile-nav')) return;
    const home = !!nav.closest('.site-header');
    const links = Array.from(nav.children).filter(el => el.tagName === 'A');
    const items = home ? links : links.slice(1);
    if (!items.length) return;
    const group = document.createElement('div');
    group.id = 'academic-nav-links'; group.className = 'academic-nav-links';
    nav.insertBefore(group, items[0]);
    items.forEach(link => group.appendChild(link));
    const menu = document.createElement('button');
    menu.type = 'button'; menu.className = 'academic-mobile-menu';
    menu.textContent = 'Menu'; menu.setAttribute('aria-controls', group.id);
    menu.setAttribute('aria-expanded', 'false'); menu.setAttribute('aria-label', 'Open navigation');
    nav.insertBefore(menu, group);
    nav.classList.add('academic-mobile-nav');
    function setOpen(open) {
      nav.classList.toggle('is-open', open);
      menu.setAttribute('aria-expanded', String(open));
      menu.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
      menu.textContent = open ? 'Close' : 'Menu';
    }
    menu.addEventListener('click', () => setOpen(!nav.classList.contains('is-open')));
    group.addEventListener('click', e => { if (e.target.closest('a')) setOpen(false); });
    document.addEventListener('click', e => { if (!nav.contains(e.target)) setOpen(false); });
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && nav.classList.contains('is-open')) { setOpen(false); menu.focus(); }
    });
    const narrow = window.matchMedia('(max-width:820px)');
    if (narrow.addEventListener) narrow.addEventListener('change', () => setOpen(false));
    else if (narrow.addListener) narrow.addListener(() => setOpen(false));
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
    themeIcon = document.createElement('span');
    themeIcon.className = 'theme-icon';
    themeIcon.setAttribute('aria-hidden', 'true');
    themeName = document.createElement('span');
    themeName.className = 'theme-name';
    themeName.setAttribute('aria-hidden', 'true');
    toggle.replaceChildren(themeIcon, themeName);
    toggle.addEventListener('click', () => apply(mode === 'dark' ? 'light' : 'dark', true));
    apply(mode);
    setupMobileNavigation();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount, {once:true});
  else mount();
  window.addEventListener('storage', e => { if (e.key === key || e.key === null) apply(e.newValue); });
})();
"""
# Content-derived versions keep browser caches synchronized with the deployed theme.
# The original unversioned resource paths remain valid for the separate report archive.
THEME_VERSION = sha256((CSS + JS).encode("utf-8")).hexdigest()[:12]
HEAD = (f'<link id="academic-theme-css" rel="stylesheet" href="/resources/academic-theme.css?v={THEME_VERSION}">'
        f'<script id="academic-theme-js" src="/resources/academic-theme.js?v={THEME_VERSION}"></script>')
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
        # All generated pages, including optional explainers, now exist.
        from site_notices import add_rights_footers
        add_rights_footers(args.site)
