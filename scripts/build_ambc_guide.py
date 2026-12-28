"""Build the separately editable AmBC reading guide; no external calls at build time."""
import json
import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

SITE = 'https://anuranjan-jha.github.io/'
GUIDE = '/research-explainers/ambc-detection-guide/'
ROOT = Path(__file__).resolve().parent / 'ambc-guide'
ROMANS = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X']


def parse_source(source):
    parts = re.split(r'^## ([a-z0-9-]+) \| (.+)$', source, flags=re.M)
    if len(parts) < 4 or (len(parts)-1) % 3:
        raise ValueError('Expected at least one section: ## slug | Section title')
    seen = set()
    result = []
    for slug, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        if slug in seen:
            raise ValueError('Duplicate section slug: '+slug)
        seen.add(slug)
        match = re.search(r'^\$\$\s*\n(.*?)\n\$\$\s*$', body, flags=re.M|re.S)
        if not match:
            raise ValueError('Missing main display equation in '+slug)
        intro = body[:match.start()].strip()
        tex = match.group(1).strip()
        tail = body[match.end():].strip().splitlines()
        comments = []
        while tail and (not tail[0].strip() or tail[0].startswith('- ')):
            line = tail.pop(0)
            if line.startswith('- '):
                comments.append(line[2:])
        if not comments:
            raise ValueError('Missing explanatory bullets in '+slug)
        extras = re.split(r'^### (.+)$', '\n'.join(tail), flags=re.M)
        if extras[0].strip():
            raise ValueError('Use ### Proof or ### heading for additional material in '+slug)
        result.append((slug,title,intro,tex,comments,list(zip(extras[1::2],extras[2::2]))))
    return result


LABEL = re.compile(r"\\label\{(eq:[A-Za-z0-9_-]+)\}")
REF = re.compile(r"\\eqref\{(eq:[A-Za-z0-9_-]+)\}")


def clean_tex(tex):
    return LABEL.sub('',tex).strip()


def source_title(source):
    title=re.search(r'^# (.+)$',source,re.M)
    if not title:
        raise ValueError('Guide source must begin with a title')
    return title.group(1).strip()


def equation_labels(source):
    result={}
    for i,match in enumerate(re.finditer(r'^\$\$\s*\n(.*?)\n\$\$\s*$',source,flags=re.M|re.S),1):
        for label in LABEL.findall(match.group(1)):
            if label in result:
                raise ValueError('Duplicate equation label: '+label)
            result[label]=i
    missing=set(REF.findall(source))-result.keys()
    if missing:
        raise ValueError('Unresolved equation references: '+', '.join(sorted(missing)))
    return result


# Explicit standard Unicode mathematical alphabets make the roman/bold/script
# distinction robust in browsers that implement only mathvariant=normal.
VARIANT_START={
    'bold': (0x1D400,0x1D41A,0x1D7CE),
    'double-struck': (0x1D538,0x1D552,0x1D7D8),
    'script': (0x1D49C,0x1D4B6,None),
    'sans-serif': (0x1D5A0,0x1D5BA,0x1D7E2),
    'bold-italic': (0x1D468,0x1D482,None),
}
VARIANT_EXCEPTIONS={
    'double-struck':dict(zip('CHNPQRZ','ℂℍℕℙℚℝℤ')),
    'script':dict(zip('BEFHILMRego','ℬℰℱℋℐℒℳℛℯℊℴ')),
}

def math_glyphs(text,variant):
    starts=VARIANT_START[variant];special=VARIANT_EXCEPTIONS.get(variant,{})
    def one(c):
        if c in special:return special[c]
        if 'A'<=c<='Z':return chr(starts[0]+ord(c)-65)
        if 'a'<=c<='z':return chr(starts[1]+ord(c)-97)
        if '0'<=c<='9' and starts[2] is not None:return chr(starts[2]+ord(c)-48)
        return c
    return ''.join(one(c) for c in text)


def normalize_math_variants(markup):
    def convert(m):
        tag,variant,value=m.groups()
        if variant not in VARIANT_START:return m.group(0)
        return '<'+tag+' mathvariant="normal" data-math-variant="'+variant+'">'+math_glyphs(value,variant)+'</'+tag+'>'
    return re.sub(r'<(mi|mn|mtext) mathvariant="([^"]+)">([A-Za-z0-9]+)</\1>',convert,markup)


def math_expressions(source):
    return sorted({('display', clean_tex(m.group(1))) for m in re.finditer(r'^\$\$\s*\n(.*?)\n\$\$\s*$', source, flags=re.M|re.S)} | {('inline',m.group(1)) for m in re.finditer(r'\\\((.*?)\\\)',source,flags=re.S)})



def aligned_markup(tex, markup):
    """Use an HTML grid for top-level LaTeX aligned environments.

    Chromium's native MathML table renderer can ignore columnalign, so
    relations drift between rows. Isolate each cell as display-style MathML
    and let CSS share right/left column tracks. Nested matrices stay intact.
    """
    if not tex.strip().startswith(r"\begin{aligned}") or not tex.strip().endswith(r"\end{aligned}"):
        return markup
    ns = "{http://www.w3.org/1998/Math/MathML}"
    try:
        table = ET.fromstring(markup).find(f"{ns}math/{ns}semantics/{ns}mtable")
        if table is None:
            return markup
        rows = [list(row.findall(ns+"mtd")) for row in table.findall(ns+"mtr")]
        columns = len(rows[0]) if rows else 0
        if columns < 2 or any(len(row) != columns for row in rows):
            return markup
        parts = []
        for row in rows:
            for j, cell in enumerate(row):
                # Serialize MathML without namespace prefixes; HTML switches to
                # the actual MathML namespace at the outer math element.
                for child in cell.iter():
                    child.tag = child.tag.removeprefix(ns)
                inner = ''.join(ET.tostring(c, encoding='unicode') for c in cell)
                side = 'right' if j % 2 == 0 else 'left'
                parts.append(f'<div class="math-align-cell {side}"><math xmlns="http://www.w3.org/1998/Math/MathML" display="block">{inner}</math></div>')
        return '<div class="math-align-grid" role="group" aria-label="Aligned equations" style="--math-columns:'+str(columns)+'">'+''.join(parts)+'</div>'
    except (ET.ParseError, ValueError):
        return markup

def render_page(source, template, cache):
    eq = 0
    labels = equation_labels(source)
    guide_title = source_title(source)
    def math(tex, display=False):
        if display: tex=clean_tex(tex)
        key = ('display' if display else 'inline')+'|'+tex
        markup = cache.get(key)
        if markup is None:
            # New/edited equations are rendered in the browser. Never show raw TeX.
            markup = '<span class="math-fallback" data-tex="'+escape(tex,quote=True)+'" data-display="'+str(display).lower()+'" aria-label="Mathematical expression">Rendering equation…</span>'
        markup = normalize_math_variants(markup)
        if display:
            return '<div class="math-display">'+aligned_markup(tex,markup)+'</div>'
        return '<span class="math-inline">'+markup+'</span>'
    def inline(s):
        pieces = re.split(r'(\\\(.*?\\\))',s,flags=re.S)
        def prose_text(value):
            result=[];start=0
            for ref in REF.finditer(value):
                number=labels[ref.group(1)]
                result.append(escape(value[start:ref.start()]))
                result.append(f'<a class="equation-reference" href="#eq-{number}" data-eqref="{number}" aria-label="Equation {number}">({number})</a>')
                start=ref.end()
            result.append(escape(value[start:]));return ''.join(result)
        return ''.join(math(p[2:-2]) if p.startswith('\\(') and p.endswith('\\)') else prose_text(p) for p in pieces)
    def copy(tex):
        return '<button type="button" class="copy-latex" data-latex="'+escape(clean_tex(tex),quote=True)+'">Copy LaTeX</button>'
    def numbered(tex, main=False):
        nonlocal eq
        eq += 1
        for label in LABEL.findall(tex):
            if labels[label]!=eq: raise ValueError('Equation label order mismatch: '+label)
        display = '<div class="numbered-equation" id="eq-'+str(eq)+'">'+math(tex,True)+'<span class="equation-number">('+str(eq)+')</span></div>'
        return display if main else '<div class="supporting-equation">'+display+'<div class="supporting-copy">'+copy(tex)+'</div></div>'
    def prose(s, prefix):
        pieces = re.split(r'^\$\$\s*\n(.*?)\n\$\$\s*$',s.strip(),flags=re.M|re.S)
        html = []
        for i, part in enumerate(pieces):
            if i%2:
                html.append(numbered(part.strip()))
            else:
                for j,p in enumerate(re.split(r'\n\s*\n',part.strip())):
                    if p.strip():
                        html.append('<p id="'+prefix+'-'+str(i)+'-'+str(j)+'" data-annotatable>'+inline(p.replace('\n',' '))+'</p>')
        return ''.join(html)
    sections = []; nav = []
    for i,(slug,title,intro,tex,comments,extras) in enumerate(parse_source(source),1):
        num=str(i).zfill(2); roman=ROMANS[i-1] if i<=len(ROMANS) else str(i)
        nav.append('<li><a href="#'+slug+'">'+roman+'. '+escape(title)+'</a></li>')
        introhtml=prose(intro,'intro-'+slug)
        main = numbered(tex, True)
        lines = ''.join('<li id="comment-'+slug+'-'+str(j)+'" data-annotatable><span class="line-original">'+inline(c)+'</span></li>' for j,c in enumerate(comments,1))
        card='<div class="equation-card"><div class="card-bar"><span>Equation ('+str(eq)+')</span>'+copy(tex)+'</div>'+main+'<div class="breakdown"><div class="breakdown-title">Notation and interpretation</div><ul>'+lines+'</ul></div></div>'
        more=[]
        for j,(heading,body) in enumerate(extras,1):
            content=prose(body,'extra-'+slug+'-'+str(j))
            if heading.casefold()=='proof':
                more.append('<details class="proof"><summary><span class="plus" aria-hidden="true"></span> Expand algebraic proof</summary><div class="proof-body">'+content+'</div></details>')
            else:
                more.append('<div class="insight"><h3>'+escape(heading)+'</h3>'+content+'</div>')
        sections.append('<section class="step" id="'+slug+'" data-step="'+str(i)+'"><div class="step-kicker">Step '+num+'</div><h2 id="heading-'+slug+'" data-annotatable>'+roman+'. '+escape(title)+'</h2><div class="step-intro">'+introhtml+'</div>'+card+''.join(more)+'</section>')
    return template.replace('__GUIDE_TITLE__',escape(guide_title,quote=True)).replace('<!-- CONTENT -->','\n'.join(sections),1).replace('<!-- STEP_NAV -->',''.join(nav),1)


def append_once(path, marker, addition):
    if not path.is_file():
        return False
    text=path.read_text(encoding='utf-8')
    if addition in text:
        return True
    if text.count(marker)!=1:
        print(f'::warning::Optional reading-guide link skipped for {path}: unexpected structure')
        return False
    path.write_text(text.replace(marker,addition+marker,1),encoding='utf-8')
    return True



def place_home_guide(path, full_link):
    """Surface the optional guide once inside the relevant research card."""
    if not path.is_file():
        return False
    text = path.read_text(encoding='utf-8')
    # Remove only the exact previously generated homepage link, not user-authored
    # links. If the card changes in the future, retain the previous placement.
    legacy = '<p class="resource-links">'+full_link+'</p>\n    '
    candidate = text.replace(legacy, '', 1)
    cards = list(re.finditer(
        r'(<article class="research-card">\s*<h3>Ambient backscatter communication</h3>.*?)(</article>)',
        candidate, flags=re.S|re.I))
    href_pattern = r'href=["\']'+re.escape(GUIDE)+r'["\']'
    if len(cards) != 1:
        if re.search(href_pattern, text):
            return True
        return append_once(path,'<div class="pub-list" id="publication-list">',legacy)
    card = cards[0]
    if GUIDE not in card.group(1):
        # Preserve any unrelated user-authored links rather than adding duplicates.
        if re.search(href_pattern, candidate):
            print('::warning::Existing homepage guide link retained')
            if candidate != text:
                path.write_text(candidate,encoding='utf-8')
            return True
        addition = '<div class="item-links"><a href="'+GUIDE+'">AmBC detection fundamentals ↗</a></div>'
        candidate = candidate[:card.start(2)]+addition+candidate[card.start(2):]
    if candidate != text:
        path.write_text(candidate,encoding='utf-8')
    return True


def publish_ambc_guide(out):
    """One independent educational page, included in the existing Pages build."""
    out=Path(out)
    source=(ROOT/'content.md').read_text(encoding='utf-8')
    template=(ROOT/'template.html').read_text(encoding='utf-8')
    cache=json.loads((ROOT/'math-cache.json').read_text(encoding='utf-8'))
    html=render_page(source,template,cache)
    dest=out/GUIDE.strip('/')
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'index.html').write_text(html,encoding='utf-8')
    label=source_title(source)
    link='<a href="'+GUIDE+'">'+escape(label)+' ↗</a>'
    catalogue=out/'research-explainers'/'index.html'
    item='<li>'+link+'<br><small>Single-antenna received-signal model, Neyman–Pearson detection, and conditional false-alarm and detection probabilities; optional live walkthrough.</small></li>'
    if catalogue.is_file():
        # Present the fundamentals before their reviewed extensions.
        catalog_text=catalogue.read_text(encoding='utf-8')
        if item not in catalog_text and catalog_text.count('<ul>')==1:
            catalogue.write_text(catalog_text.replace('<ul>','<ul>'+item,1),encoding='utf-8')
        elif item not in catalog_text:
            append_once(catalogue,'</ul>',item)
    else:
        catalogue.write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Research Explainers | Anuranjan Jha</title></head><body><main><h1>Research explainers</h1><ul>'+item+'</ul><p><a href="/#publications">Return to publications</a></p></main></body></html>',encoding='utf-8')
    # A single homepage link is placed in the AmBC research card; contextual
    # links on the publication and explainer pages remain unchanged.
    place_home_guide(out/'index.html',link)
    append_once(out/'publications'/'index.html','</main>','<p>'+link+'</p>')
    eucnc=out/'research-explainers'/'eucnc-2025'/'index.html'
    if eucnc.is_file() and GUIDE not in eucnc.read_text(encoding='utf-8'):
        append_once(eucnc,'</main>','<p>'+link+'</p>')
    # Add a link to the already-deployed EuCNC landing page if present.
    append_once(out/'publications'/'p-6a92aa65f3482ce0557e'/'index.html','</main>','<p>'+link+'</p>')
    # Append the same canonical public page to both existing sitemap formats.
    # The existing report/indexing gates and the sitemap generator stay untouched.
    url=SITE+GUIDE.lstrip('/')
    xml=out/'sitemap.xml'; plain=out/'sitemap.txt'
    if xml.is_file() and plain.is_file():
        import xml.etree.ElementTree as ET
        ns='{http://www.sitemaps.org/schemas/sitemap/0.9}'
        raw=xml.read_text(encoding='utf-8'); txt=plain.read_text(encoding='utf-8')
        locations={x.text for x in ET.fromstring(raw).iter(ns+'loc')}
        if locations != set(txt.splitlines()):
            print('::warning::Guide sitemap entry skipped: existing sitemap sets differ')
        elif url not in locations:
            # Preserve the existing XML namespace and all existing URL entries.
            end=re.search(r'</(?:[A-Za-z0-9_]+:)?urlset>\s*$',raw)
            if end:
                prefix=end.group().split('urlset')[0][2:]
                addition='<'+prefix+'url><'+prefix+'loc>'+url+'</'+prefix+'loc></'+prefix+'url>'
                candidate=raw[:end.start()]+addition+raw[end.start():]
                if {x.text for x in ET.fromstring(candidate).iter(ns+'loc')} == locations|{url}:
                    xml.write_text(candidate,encoding='utf-8')
                    plain.write_text(txt.rstrip('\n')+'\n'+url+'\n',encoding='utf-8')
    print('Optional AmBC derivation guide built; existing links, CV and report metadata unchanged.')
