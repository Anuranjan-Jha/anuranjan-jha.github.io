"""Build non-CV academic website enhancements from verified public sources."""
import datetime as dt
import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

from build_academic_resources import records_from, bibtex, doi_url
from academic_credentials import render_training, render_undergraduate_distinction

SITE = "https://anuranjan-jha.github.io/"
OWNER = "Anuranjan-Jha"
ORCID = "0009-0007-7657-2389"
OUT = Path("_site")
RES = OUT / "resources"
USER_AGENT = "Anuranjan-Jha-academic-site-maintenance/1.0"
PUBLIC_PROFILE = "https://github.com/" + OWNER
ARCHIVE = SITE + "reports/"
CHECK_HOSTS = {"anuranjan-jha.github.io", "github.com", "doi.org", "orcid.org",
               "faculty.iitmandi.ac.in", "infocomm.iitmandi.ac.in", "scee.iitmandi.ac.in",
               "ieeexplore.ieee.org", "sites.google.com", "avatars.githubusercontent.com"}


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def request(url, method="GET", headers=None, timeout=10):
    return urlopen(Request(url, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})}), timeout=timeout)


def public_code():
    """Only actively opted-in, owned, publicly visible repositories; never credentials or private repositories."""
    items = []
    try:
        for page in range(1, 11):
            url = f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}&sort=updated"
            with request(url, headers={"Accept": "application/vnd.github+json"}, timeout=12) as response:
                raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError("Repository metadata too large")
            records = json.loads(raw)
            if not isinstance(records, list):
                raise ValueError("Unexpected public repository response")
            for r in records:
                name = r.get("name", "")
                if (r.get("owner", {}).get("login", "").casefold() != OWNER.casefold()
                        or r.get("private") is not False or r.get("visibility") != "public"
                        or r.get("fork") or r.get("archived") or r.get("disabled")
                        or "research-code" not in (r.get("topics") or [])
                        or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name)):
                    continue
                url = f"{PUBLIC_PROFILE}/{name}"
                if str(r.get("html_url", "")).casefold() != url.casefold():
                    continue
                items.append({"name": name, "url": url,
                              "description": " ".join(str(r.get("description") or "").split())[:240],
                              "language": str(r.get("language") or "")[:40],
                              "paper_topics": sorted(t for t in (r.get("topics") or []) if isinstance(t, str) and re.fullmatch(r"paper-[0-9a-f]{20}", t))})
            if len(records) < 100:
                break
        else:
            raise ValueError("Public repository pagination incomplete")
        return {"owner": OWNER, "status": "checked", "repositories": items}
    except (OSError, ValueError, TypeError, AttributeError, URLError) as exc:
        # Do not retain a potentially stale list if repository visibility could have changed.
        print(f"::warning::Public research-code catalogue unavailable ({type(exc).__name__}); no repositories inferred.")
        return {"owner": OWNER, "status": "unavailable", "repositories": []}


def bibliography(records):
    citations = {}
    for r in records:
        entry = bibtex([r]).split("\n\n", 1)[1].strip()
        citations[r["doi"]] = {"bibtex": entry, "title": r["title"], "year": r["year"],
                                 "date": r["published_date"], "type": r["type"], "venue": r["venue"]}
    return {"orcid": ORCID, "citations": citations}


def scholarly_metadata(records):
    person_id = SITE + "#person"
    person = {"@type":"Person","@id":"https://anuranjan-jha.github.io/#person","name":"Anuranjan Jha","url":"https://anuranjan-jha.github.io/","jobTitle":"Ph.D. Research Scholar","image":"https://avatars.githubusercontent.com/u/94883810?v=4","affiliation":{"@type":"CollegeOrUniversity","name":"Indian Institute of Technology Mandi","alternateName":"IIT Mandi"},"sameAs":["https://orcid.org/0009-0007-7657-2389","https://scholar.google.com/citations?user=zMdhWm8AAAAJ","https://ieeexplore.ieee.org/author/37085521752","https://github.com/Anuranjan-Jha","https://www.linkedin.com/in/anuranjanjha/","https://www.researchgate.net/profile/Anuranjan-Jha","https://www.webofscience.com/wos/author/record/QWD-9941-2026"],"knowsAbout":["Wireless communications","Statistical Signal Processing","Ambient Backscatter Communication (AmBC)","Multi-antenna systems","Intelligent Reflecting Surfaces (IRS) and Reconfigurable Intelligent Surfaces (RIS)"]}
    profile = {"@type":"ProfilePage","@id":"https://anuranjan-jha.github.io/#profilepage","url":"https://anuranjan-jha.github.io/","name":"Anuranjan Jha | Ph.D. Scholar, IIT Mandi — Wireless Communications","mainEntity":{"@id":"https://anuranjan-jha.github.io/#person"},"isPartOf":{"@id":"https://anuranjan-jha.github.io/#website"}}
    website = {"@type":"WebSite","@id":"https://anuranjan-jha.github.io/#website","url":"https://anuranjan-jha.github.io/","name":"Anuranjan Jha | Academic Homepage","author":{"@id":"https://anuranjan-jha.github.io/#person"}}
    articles = []
    for r in records:
        url = doi_url(r["doi"])
        author = [{"@type": "Person", "name": a, **({"@id": person_id} if a.casefold() == "anuranjan jha" else {})} for a in r["authors"]]
        article = {"@type": "ScholarlyArticle", "@id": url, "url": url, "name": r["title"],
                   "headline": r["title"], "identifier": r["doi"], "author": author,
                   "isPartOf": {"@type": "Periodical" if r["type"] == "journal-article" else "CreativeWork", "name": r["venue"]}}
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["published_date"]):
            article["datePublished"] = r["published_date"]
        else:
            article["temporalCoverage"] = r["published_date"]  # do not invent a missing month/day
        articles.append(article)
    return {"@context": "https://schema.org", "@graph": [person, profile, website, *articles]}


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self.urls.append(a["href"])
        if tag == "img" and a.get("src"):
            self.urls.append(a["src"])


def links_in(html):
    parser = Links()
    parser.feed(html)
    return parser


def check_remote(url):
    def attempt(method):
        try:
            headers = {"Range": "bytes=0-0"} if method == "GET" else {}
            with request(url, method=method, headers=headers, timeout=8) as response:
                return response.status
        except HTTPError as exc:
            return exc.code
        except (URLError, OSError, ValueError):
            return None
    status = attempt("HEAD")
    if status in (404, 405, 410, 501):
        status = attempt("GET")  # confirm missing/unsupported HEAD without downloading the file
    if status is not None and 200 <= status < 400:
        return "ok", status
    if status in (404, 410):
        return "missing", status
    return "unconfirmed", status


def monitor_links(html, records, repos):
    parser = links_in(html)
    remote = set()
    local_missing = []
    generated_links = [href for folder in ("publications", "technical-reports")
                       for page in (OUT / folder).rglob("index.html")
                       for href in links_in(page.read_text(encoding="utf-8")).urls]
    for href in parser.urls + generated_links + [doi_url(r["doi"]) for r in records] + [r["url"] for r in repos]:
        if href.startswith(("mailto:", "tel:")):
            continue
        u = urlsplit(urljoin(SITE, href))
        if u.scheme != "https":
            continue
        if u.hostname == "anuranjan-jha.github.io" and not u.path.startswith("/reports/"):
            if u.path in ("", "/", "/index.html"):
                if u.fragment and u.fragment not in parser.ids:
                    local_missing.append("#" + u.fragment)
            elif not ((OUT / unquote(u.path.lstrip("/"))).is_file() or (OUT / unquote(u.path.lstrip("/")) / "index.html").is_file()):
                local_missing.append(u.path)
            continue
        if u.hostname in CHECK_HOSTS:
            remote.add(u._replace(fragment="").geturl())
    for path in sorted(set(local_missing)):
        print(f"::warning::Local website link not found: {path}")
    results = []
    if os.environ.get("GITHUB_EVENT_NAME") in {"schedule", "workflow_dispatch"}:
        try:
            with request(ARCHIVE, timeout=10) as response:
                raw = response.read(1_000_001)
            if len(raw) <= 1_000_000:
                for href in links_in(raw.decode("utf-8", errors="replace")).urls:
                    u = urlsplit(urljoin(ARCHIVE, href))
                    if u.scheme == "https" and u.hostname == "anuranjan-jha.github.io" and u.path.startswith("/reports/") and u.path.lower().endswith(".pdf"):
                        remote.add(u._replace(fragment="").geturl())
        except (OSError, URLError, ValueError):
            print("::warning::Report archive link check unavailable; no links changed.")
        urls = sorted(remote)
        if len(urls) > 100:
            # Rotate the bounded check across days if the site grows.
            start = (dt.date.today().toordinal() * 100) % len(urls)
            urls = (urls[start:] + urls[:start])[:100]
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = [(url, *result) for url, result in zip(urls, pool.map(check_remote, urls))]
        for url, status, code in results:
            if status == "missing":
                print(f"::warning::Public link returned HTTP {code}: {url}")
    missing = [(url, code) for url, status, code in results if status == "missing"]
    uncertain = [(url, code) for url, status, code in results if status == "unconfirmed"]
    summary = ["## Academic website link health", "", f"Local missing links/anchors: {len(set(local_missing))}",
               f"Remote links checked: {len(results)} (scheduled or manual; push runs check local paths only)",
               f"Confirmed missing: {len(missing)} · Unconfirmed (rate limit, restricted or transient): {len(uncertain)}", "",
               "Links are never automatically rewritten. Google Scholar, LinkedIn and other restricted/social pages are not automatically probed."]
    summary += [f"- Missing: {url} (HTTP {code})" for url, code in missing]
    summary += [f"- Unconfirmed: {url} ({code or 'network unavailable'})" for url, code in uncertain]
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write("\n".join(summary) + "\n")
    print(f"Website links: {len(set(local_missing))} local warnings; {len(results)} remote checks; {len(missing)} missing; {len(uncertain)} unconfirmed.")



# Build crawlable pages and a standards-based feed from the same public verified data.
from html import escape as h
from email.utils import format_datetime
import xml.etree.ElementTree as ET


class ReportTable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.table, self.row, self.cell = [], None, None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = {"text": [], "links": [], "date": ""}
        elif self.cell is not None:
            if tag == "a" and a.get("href"):
                self.cell["links"].append(a["href"])
            if tag == "time" and a.get("datetime"):
                self.cell["date"] = a["datetime"]

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"].append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.cell["text"] = " ".join("".join(self.cell["text"]).split())
            self.row.append(self.cell)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def catalogue_reports():
    # A failed or unrecognized catalogue must not deploy an incomplete archive.
    with request(ARCHIVE, timeout=20) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Unexpected report catalogue size")
    parser = ReportTable()
    parser.feed(raw.decode("utf-8"))
    tables = [t for t in parser.tables if t and {"Report ID", "Files", "Concept DOI"}.issubset({c["text"] for c in t[0]})]
    if len(tables) != 1:
        raise ValueError("Report catalogue table unavailable; preserving previous deployment")
    reports = []
    seen = set()
    for cells in tables[0][1:]:
        if len(cells) != 4 or not re.fullmatch(r"TR-\d{3,}", cells[0]["text"]):
            continue
        rid = cells[0]["text"]
        pdfs = []
        for href in cells[2]["links"]:
            url = urljoin(ARCHIVE, href)
            u = urlsplit(url)
            if (u.scheme == "https" and u.netloc == "anuranjan-jha.github.io"
                    and u.path.startswith("/reports/" + rid.lower() + "/")
                    and u.path.lower().endswith(".pdf") and not u.query and not u.fragment):
                pdfs.append(url)
        if not pdfs:
            continue
        title, sep, authors = cells[1]["text"].rpartition(" — ")
        if not sep:
            title, authors = cells[1]["text"], ""
        title = re.sub(r"^Technical Report:\s*", "", title, flags=re.I)
        if not title or rid in seen:
            raise ValueError("Invalid or duplicate report catalogue record")
        seen.add(rid)
        date = ""
        if cells[2]["date"]:
            try:
                date = dt.datetime.fromisoformat(cells[2]["date"].replace("Z", "+00:00")).astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()
            except ValueError:
                pass
        paper_match = re.search(r"Associated paper date:\s*(\d{4}-\d{2}-\d{2})", cells[2]["text"])
        paper_date = paper_match.group(1) if paper_match and valid_date(paper_match.group(1)) else ""
        reports.append({"id": rid, "title": title, "authors": authors, "pdfs": sorted(set(pdfs)), "date": date, "paper_date": paper_date,
                        "doi_status": cells[3]["text"] or "Not yet registered",
                        "path": "technical-reports/" + rid.lower() + "/"})
    # Preserve the cleared conference reports; withheld reports are absent by design.
    if not {"TR-002", "TR-003"}.issubset(seen):
        raise ValueError("Existing public report entries were not returned; preserving previous deployment")
    return sorted(reports, key=lambda r: (r["date"], int(r["id"][3:])), reverse=True)


def anchor(url, text):
    return '<a href="' + h(url, quote=True) + '">' + h(text) + '</a>'


def tag_meta(name, text):
    return '<meta name="' + h(name, quote=True) + '" content="' + h(str(text), quote=True) + '">'


# Apply a single rolling rule to every verified category on the generated catalogues.
# No badge is stored in source data; expiration works even without a site rebuild.
RECENT_BADGES_CSS = """ .news-new{display:inline-block;margin-left:.55em;padding:1px 5px;vertical-align:1px;border:1px solid #bf7827;border-radius:4px;background:#ffedbb;color:#8a3408;font:800 .65rem/1.35 system-ui,sans-serif;letter-spacing:.035em;white-space:nowrap;animation:news-new-blink .9s ease-in-out infinite}
@keyframes news-new-blink{0%,100%{background:#ffedbb;border-color:#bf7827}50%{background:#fffaf0;border-color:#f0d9ac}}
@media(prefers-reduced-motion:reduce){.news-new{animation:none!important}} """
RECENT_BADGES_JS = r"""<script>
(() => {
  'use strict';
  function recentEntries(rows, now = new Date()) {
    const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now).filter(p=>p.type!=='literal').map(p=>[p.type,p.value]));
    const today = parts.year+'-'+parts.month+'-'+parts.day;
    const year = Number(parts.year)-1;
    const day = Math.min(Number(parts.day),new Date(Date.UTC(year,Number(parts.month),0)).getUTCDate());
    const cutoff = String(year).padStart(4,'0')+'-'+parts.month+'-'+String(day).padStart(2,'0');
    const marked = new Set(), counts = new Map();
    for (const row of [...rows].sort((a,b)=>b.date.localeCompare(a.date)||a.title.localeCompare(b.title,'en'))) {
      if (!/^\d{4}(?:-\d{2}(?:-\d{2})?)?$/.test(row.date)) continue;
      const earliest = row.date.length===4?row.date+'-01-01':row.date.length===7?row.date+'-01':row.date;
      const timestamp = Date.parse(earliest+'T00:00:00Z');
      if (!Number.isFinite(timestamp)||new Date(timestamp).toISOString().slice(0,10)!==earliest||earliest<=cutoff||earliest>today||(counts.get(row.category)||0)>=3) continue;
      counts.set(row.category,(counts.get(row.category)||0)+1);
      marked.add(row);
    }
    return {today,marked};
  }
  const rows = [...document.querySelectorAll('[data-recent-category][data-recent-date]')].flatMap(node=>{
    const target = node.querySelector('[data-recent-target]');
    return target?[{category:node.dataset.recentCategory,date:node.dataset.recentDate,title:target.textContent.trim(),target}]:[];
  });
  if (!rows.length) return;
  let renderedDay = '';
  function refresh() {
    const {today,marked} = recentEntries(rows);
    if (today===renderedDay) return;
    renderedDay = today;
    for (const row of rows) {
      row.target.querySelectorAll('.news-new').forEach(badge=>badge.remove());
      if (!marked.has(row)) continue;
      const badge = document.createElement('span');
      badge.className = 'news-new';
      badge.textContent = 'NEW';
      row.target.append(badge);
    }
  }
  refresh();
  setInterval(refresh,60000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh();});
})();
</script>"""


def recent_attrs(category, date):
    """Only a verified record's original date can establish recency."""
    date = valid_date(date)
    return (' data-recent-category="' + h(category, quote=True) + '" data-recent-date="' + h(date, quote=True) + '"') if date else ""


def write_page(path, title, description, body, meta=(), extra_style=""):
    url = SITE + path
    dest = OUT / path / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    style = """*{box-sizing:border-box}body{margin:0;background:#fcfcfa;color:#172c3a;font:16px/1.65 system-ui,sans-serif}header{background:#102c3d;color:white;padding:18px 24px}nav,main,footer{max-width:900px;margin:auto}nav{display:flex;gap:20px;flex-wrap:wrap}nav a{color:white}main{padding:35px 24px 60px}h1{font:2rem/1.25 Georgia,serif;margin:15px 0 20px}h2{font:1.3rem Georgia,serif}a{color:#075b5b;text-underline-offset:3px}ul{padding-left:22px}li{margin-bottom:20px}small,.muted{color:#566a73}pre{white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid #dce6e7;padding:16px;background:#eef5f4;border-radius:8px}footer{padding:20px 24px;border-top:1px solid #dce6e7}a:focus-visible{outline:3px solid #087a78} @media(max-width:600px){h1{font-size:1.65rem}nav{gap:12px}}"""
    nav = "".join(anchor(SITE + p, label) for p, label in (("", "Anuranjan Jha"), ("publications/", "Publications"), ("technical-reports/", "Technical reports"), ("research-updates/", "Research updates"), ("rss.xml", "RSS")))
    dest.write_text('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                    + '<title>' + h(title) + ' | Anuranjan Jha</title>' + tag_meta("description", description)
                    + '<link rel="canonical" href="' + h(url, quote=True) + '">'
                    + '<link rel="alternate" type="application/rss+xml" title="Research updates" href="' + SITE + 'rss.xml">'
                    + ''.join(tag_meta(key, value) for key, value in meta if value)
                    + '<style>' + style + extra_style + RECENT_BADGES_CSS + '</style></head><body><header><nav aria-label="Site navigation">' + nav + '</nav></header><main>'
                    + '<h1>' + h(title) + '</h1>' + body + (RECENT_BADGES_JS if 'data-recent-category=' in body else '') + '</main><footer>' + anchor(SITE, "Academic homepage")
                    + ' · Indian Institute of Technology Mandi</footer></body></html>\n', encoding="utf-8")


def publication_path(doi):
    # DOI-based identifier stays unchanged if title, author formatting or venue changes.
    return "publications/p-" + hashlib.sha256(doi.casefold().encode()).hexdigest()[:20] + "/"


def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value):
        return ""
    try:
        parts = [int(x) for x in value.split("-")]
        if dt.date(*(parts + [1] * (3-len(parts)))) > dt.date.today():
            return ""
    except ValueError:
        return ""
    return value


def rss_items(news, records, reports):
    items = []
    for r in records:
        url = SITE + publication_path(r["doi"])
        items.append(("Publication", r["title"], url, r["published_date"], r["venue"], url, True))
    for r in reports:
        url = SITE + r["path"]
        items.append(("Technical report", r["title"], url, r["date"], r["id"] + " · " + r["authors"] + (" · Associated paper date: " + r["paper_date"] if r["paper_date"] else ""), url, True))
    allowed = {"https://faculty.iitmandi.ac.in/~adarsh/", "https://infocomm.iitmandi.ac.in/announcements.html",
               "https://infocomm.iitmandi.ac.in/awards.html", SITE+"#news", SITE+"#awards", "https://www.linkedin.com/in/anuranjanjha/"}
    seen = set()
    if news.get("identity") == "Anuranjan Jha" and news.get("orcid") == ORCID:
        for n in news.get("items", []):
            category, title, url, date = (n.get(k, "") for k in ("category", "title", "source_url", "date"))
            if category not in {"Award", "Talk", "Conference", "Achievement"} or url not in allowed or not valid_date(date) or not isinstance(title, str) or not title.strip() or len(title) > 240:
                continue
            key = (" ".join(title.casefold().split()), date)
            if key in seen:
                continue
            seen.add(key)
            ident = hashlib.sha256((category + "|" + title + "|" + date).encode()).hexdigest()[:24]
            items.append((category, title, url, date, "Verified public research news", "urn:anuranjan-jha:news:" + ident, False))
    return sorted(items, key=lambda i: (i[3], i[1]), reverse=True)


def write_research_updates(items, build_time):
    """Render the exact verified RSS items as an accessible, readable HTML timeline."""
    categories = ("Publication", "Technical report", "Award", "Talk", "Conference", "Achievement")
    present = {item[0] for item in items}
    options = "".join('<option value="' + h(c, quote=True) + '">' + h(c) + '</option>'
                      for c in categories if c in present)
    entries = []
    for category, title, url, date, desc, guid, permalink in items:
        when = ('<time datetime="' + h(date, quote=True) + '">' + h(date) + '</time>'
                if valid_date(date) and len(date) in (7, 10) else h(date or "Date not reported"))
        entries.append('<li class="research-entry" data-category="' + h(category, quote=True) + '"' + recent_attrs(category, date) + '>'
                       + '<div class="entry-meta"><span class="entry-kind">' + h(category) + '</span><span>' + when + '</span></div>'
                       + '<h2 data-recent-target>' + anchor(url, title) + '</h2><p>' + h(desc) + '</p></li>')
    feed = SITE + "rss.xml"
    stamp = build_time.strftime("%d %b %Y, %H:%M IST")
    body = ('<section class="updates-intro" aria-label="RSS subscription">'
            '<p class="updates-lead">Verified publications, public technical reports, awards, talks, conferences and academic achievements.</p>'
            '<div class="subscribe-panel"><div><h2>Subscribe to research updates</h2>'
            '<p>Add the feed URL to an RSS reader to receive new research updates automatically.</p></div>'
            '<label for="rss-address" class="field-label">RSS feed URL</label>'
            '<div class="feed-row"><input id="rss-address" type="url" readonly value="' + h(feed, quote=True) + '">'
            '<button id="copy-feed" type="button">Copy feed link</button></div>'
            '<div class="feed-links">' + anchor(feed, "View RSS XML") + '<span id="copy-status" role="status"></span></div></div>'
            '<p class="muted updated-label">Last updated: <time datetime="' + h(build_time.isoformat(timespec="seconds"), quote=True) + '">' + h(stamp) + '</time></p></section>'
            '<section aria-label="Research update catalogue"><div class="update-controls">'
            '<label for="update-type" class="field-label">Category<select id="update-type"><option value="">All updates</option>' + options + '</select></label>'
            '<label for="update-search" class="field-label">Search<input id="update-search" type="search" placeholder="Title, venue or keyword"></label></div>'
            '<p id="update-count" class="muted" role="status" aria-live="polite">Showing ' + str(len(items)) + ' of ' + str(len(items)) + ' updates.</p>'
            '<ul id="research-timeline" class="research-timeline">' + "".join(entries) + '</ul>'
            '<p id="no-updates" hidden>No matching updates. Try a different search or category.</p></section>')
    body += r'''<script>
(() => {
  'use strict';
  const category = document.getElementById('update-type');
  const query = document.getElementById('update-search');
  const cards = [...document.querySelectorAll('#research-timeline .research-entry')];
  const count = document.getElementById('update-count');
  const empty = document.getElementById('no-updates');
  function filter() {
    const words = query.value.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const card of cards) {
      const text = card.textContent.toLocaleLowerCase();
      const match = (!category.value || card.dataset.category === category.value) && words.every(word => text.includes(word));
      card.hidden = !match;
      if (match) shown++;
    }
    count.textContent = 'Showing ' + shown + ' of ' + cards.length + ' updates.';
    empty.hidden = shown !== 0;
  }
  category.addEventListener('change', filter);
  query.addEventListener('input', filter);
  const address = document.getElementById('rss-address');
  const status = document.getElementById('copy-status');
  document.getElementById('copy-feed').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(address.value);
      status.textContent = 'Feed link copied.';
    } catch (_) {
      address.focus(); address.select();
      status.textContent = 'Feed URL selected. Copy it to your clipboard.';
    }
  });
})();
</script>'''
    style = """.updates-lead{max-width:720px;font-size:1.05rem;margin-top:0}.subscribe-panel{border:1px solid #cbdedb;background:#eef5f4;border-radius:12px;padding:22px;margin:26px 0 14px}.subscribe-panel h2{margin:0 0 6px;font-size:1.4rem}.subscribe-panel p{margin:0 0 16px}.field-label{display:block;font-size:.85rem;font-weight:650;color:#314b57}.feed-row{display:flex;gap:10px;align-items:stretch;margin-top:5px}.feed-row input,.update-controls input,.update-controls select{width:100%;min-width:0;border:1px solid #aebfc4;border-radius:7px;background:white;color:#172c3a;padding:11px 12px;font:inherit;font-size:.94rem}.feed-row input{flex:1}.feed-row button{border:1px solid #075b5b;border-radius:7px;background:#075b5b;color:white;font:inherit;font-size:.94rem;font-weight:650;padding:10px 16px;white-space:nowrap;cursor:pointer}.feed-row button:hover{background:#054848}.feed-links{display:flex;flex-wrap:wrap;gap:12px;margin-top:10px;font-size:.9rem}.updated-label{font-size:.87rem;margin-bottom:28px}.update-controls{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:16px}.update-controls select,.update-controls input{display:block;margin-top:5px}.research-timeline{list-style:none;margin:12px 0 0;padding:0;border-top:1px solid #dce6e7}.research-entry{padding:21px 0;border-bottom:1px solid #dce6e7;margin:0}.research-entry[hidden],#no-updates[hidden]{display:none!important}.entry-meta{display:flex;align-items:center;flex-wrap:wrap;gap:10px;font-size:.84rem;color:#526770}.entry-kind{font-size:.78rem;font-weight:650;border-radius:5px;background:#e8eeee;color:#22494a;padding:3px 9px}.research-entry[data-category="Publication"] .entry-kind{background:#e1f0ed;color:#145b50}.research-entry[data-category="Technical report"] .entry-kind{background:#e6edf5;color:#2a4e74}.research-entry[data-category="Award"] .entry-kind{background:#f5eddb;color:#71571a}.research-entry h2{font:600 1.08rem/1.45 system-ui,sans-serif;margin:8px 0 4px}.research-entry h2 a{text-decoration:none}.research-entry h2 a:hover{text-decoration:underline}.research-entry p{margin:0;color:#566a73;font-size:.91rem}.feed-row button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #087a78;outline-offset:2px}@media(max-width:600px){.update-controls{grid-template-columns:1fr;gap:12px}.feed-row{flex-direction:column}.subscribe-panel{padding:17px}.feed-row button{width:100%}}"""
    write_page("research-updates/", "Research Updates & RSS", "Verified research updates and RSS feed for Anuranjan Jha, IIT Mandi.", body, extra_style=style)
    generated = (OUT / "research-updates/index.html").read_text(encoding="utf-8")
    if generated.count('class="research-entry" data-category=') != len(items):
        raise RuntimeError("Research updates HTML does not match RSS record count")
    print(f"Research updates: {len(items)} feed entries rendered; RSS link preserved.")


PUBLICATION_ARCHIVE_THRESHOLD = 20


def group_publications_by_year(cards, records, current_year=None, archive_count=None):
    """Render all papers until the verified catalogue exceeds 20 publications.

    Above that limit, keep current and preceding IST calendar years open; archive older years.

    The card HTML is preserved, including existing titles, links and badges.
    The browser's matching rule lives in assets/publication-years.js.
    """
    if current_year is None:
        ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
        current_year = dt.datetime.now(ist).year
    dates = {r["doi"].casefold(): r["published_date"] for r in records}
    groups = {}
    seen = set()
    for card in cards:
        tag = card.partition(">")[0]
        year_match = re.search(r'\bdata-year="(\d{4})"', tag)
        doi_match = re.search(r'\bdata-doi="([^"]+)"', tag)
        if not year_match or not doi_match:
            raise ValueError("Publication card must have a valid year and DOI")
        year = int(year_match.group(1))
        doi = doi_match.group(1).strip().casefold()
        if doi in seen:
            raise ValueError("Duplicate publication card DOI; preserving previous deployment")
        seen.add(doi)
        groups.setdefault(year, []).append((dates.get(doi, str(year)), card))

    sections = []
    # The all-publications page has two sections but uses the combined count.
    # Category-only pages and the homepage use the count of their own cards.
    archived = (len(seen) if archive_count is None else archive_count) > PUBLICATION_ARCHIVE_THRESHOLD
    for year, entries in sorted(groups.items(), reverse=True):
        entries.sort(key=lambda entry: entry[0], reverse=True)
        # Preserve the original card markup and date order in the flat layout.
        if not archived:
            sections.extend(card for _, card in entries)
            continue
        count = len(entries)
        open_attr = " open" if current_year - 1 <= year <= current_year else ""
        label = f"{count} paper" + ("" if count == 1 else "s")
        sections.append(
            f'<details class="publication-year-group" data-publication-year="{year}"{open_attr}>'
            f'<summary><span class="publication-year-title">{year}</span>'
            f'<span class="publication-year-count">{label}</span></summary>'
            '<div class="publication-year-items">' + "".join(card for _, card in entries)
            + '</div></details>'
        )
    return "\n      ".join(sections)


def static_publications(html, records):
    """Keep curated cards verbatim; prerender newly verified papers for no-JavaScript visitors."""
    opening = '<div class="pub-list" id="publication-list">'
    closing = '</div><p class="source-status" id="pub-empty"'
    if html.count(opening) != 1 or html.count(closing) != 1:
        raise ValueError("Unexpected static publication container")
    start = html.index(opening) + len(opening)
    end = html.index(closing, start)
    known = {doi.casefold() for doi in re.findall(r'\bdata-doi="([^"]+)"', html[start:end])}
    cards = []
    for r in sorted(records, key=lambda row: (row["published_date"], row["doi"]), reverse=True):
        doi = r["doi"].casefold()
        if doi in known:
            continue
        known.add(doi)
        label = "Journal article" if r["type"] == "journal-article" else "Conference paper"
        authors = ", ".join("<strong>" + h(a) + "</strong>" if a.casefold() == "anuranjan jha" else h(a) for a in r["authors"])
        year = h(str(r["year"]), quote=True)
        cards.append('<article class="publication" data-pub-type="' + h(r["type"], quote=True)
                     + '" data-doi="' + h(doi, quote=True) + '" data-year="' + year
                     + '"><div><div class="pub-year">' + year + '</div><div class="venue">' + label
                     + '</div></div><div><h3>' + anchor(doi_url(doi), r["title"]) + '</h3><p class="authors">'
                     + authors + '</p><p class="venue-full">' + h(r["venue"]) + '</p><div class="item-links">'
                     + anchor(doi_url(doi), "DOI ↗") + anchor(SITE + publication_path(doi), "Publication details ↗")
                     + '</div></div></article>')
    # The source index contains hand-editable, ungrouped cards. Only wrap the
    # deployed cards in year groups once the verified total exceeds the cutoff.
    original = html[start:end]
    card_pattern = r'<article class="publication"[^>]*>.*?</article>'
    curated = re.findall(card_pattern, original, re.S)
    if re.sub(card_pattern, "", original, flags=re.S).strip():
        raise ValueError("Unexpected content inside the publication-card list")
    grouped = group_publications_by_year(curated + cards, records)
    return html[:start] + "\n      " + grouped + "\n    " + html[end:]


def static_activity_years(html, current_year=None):
    """Keep all awards visible and archive older talks before the browser syncs.

    Mirror the browser layout in assets/activity-years.js. Keep the original
    card markup, dates and links verbatim, including media and source links.
    """
    if current_year is None:
        current_year = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).year
    configurations = (
        ("award-years", '<div class="awards-grid">', "</div>", r'<article class="award"[^>]*>.*?</article>', "award"),
        ("talk-years", '<ul class="timeline news-list">', "</ul>", r'<li data-news-date="[^"]+"[^>]*>.*?</li>|<li data-news-id="[^"]+"[^>]*>.*?</li>', "activity"),
    )
    for ident, body_start, body_end, card_pattern, unit in configurations:
        opening = f'<div id="{ident}" class="activity-years">'
        closing = f'</div><!-- /{ident} -->'
        if html.count(opening) != 1 or html.count(closing) != 1:
            raise ValueError(f"Unexpected year archive markers for {ident}")
        start = html.index(opening) + len(opening)
        end = html.index(closing, start)
        body = html[start:end].strip()
        if not body.startswith(body_start) or not body.endswith(body_end):
            raise ValueError(f"Unexpected curated {unit} list")
        inner = body[len(body_start):-len(body_end)]
        cards = re.findall(card_pattern, inner, re.S)
        if re.sub(card_pattern, "", inner, flags=re.S).strip():
            raise ValueError(f"Unexpected non-card content in {ident}")
        groups = {}
        for card in cards:
            match = re.search(r'\bdata-news-date="(\d{4})(?:-\d{2}(?:-\d{2})?)?"', card.partition(">")[0])
            if not match:
                raise ValueError(f"Missing dated {unit} card")
            year = int(match.group(1))
            date = re.search(r'\bdata-news-date="([^"]+)"', card.partition(">")[0]).group(1)
            groups.setdefault(year, []).append((date, card))
        if unit == "award":
            # No year disclosures for awards: all years in one chronological grid.
            entries = sorted(
                (entry for group in groups.values() for entry in group),
                key=lambda entry: entry[0], reverse=True,
            )
            html = html[:start] + body_start + "".join(card for _, card in entries) + body_end + html[end:]
            continue
        sections = []
        for year, entries in sorted(groups.items(), reverse=True):
            entries.sort(key=lambda entry: entry[0], reverse=True)
            count = len(entries)
            label = f"{count} " + (unit if count == 1 else ("awards" if unit == "award" else "activities"))
            open_attr = " open" if current_year - 1 <= year <= current_year else ""
            sections.append(
                f'<details class="activity-year-group" data-activity-year="{year}"{open_attr}>'
                f'<summary><span class="activity-year-title">{year}</span>'
                f'<span class="activity-year-count">{label}</span></summary>'
                + body_start + "".join(card for _, card in entries) + body_end + '</details>'
            )
        html = html[:start] + "\n".join(sections) + html[end:]
    return html


def static_reports(html, reports):
    """Build the no-JavaScript report catalogue from the same cleared public records."""
    opening = '<div class="report-list" id="report-list">'
    closing = '</div><p class="report-note"'
    if html.count(opening) != 1 or html.count(closing) != 1:
        raise ValueError("Unexpected static report container")
    start = html.index(opening) + len(opening)
    end = html.index(closing, start)
    cards = []
    for r in reports:
        links = "".join(anchor(pdf, unquote(urlsplit(pdf).path.rsplit("/", 1)[-1]) + " ↗") for pdf in r["pdfs"])
        links += anchor(PUBLIC_PROFILE + "/reports/tree/main/" + r["id"].lower(), "Report details ↗")
        status = "Concept DOI: " + r["doi_status"]
        if r["paper_date"]:
            status += " · Associated paper date: " + r["paper_date"]
        if r["date"]:
            status += " · First archived: " + r["date"]
        cards.append('<article class="report-card"><div class="report-id">' + h(r["id"])
                     + '</div><div><h3>' + h(r["title"]) + '</h3><p class="authors">'
                     + h(r["authors"]) + '</p><div class="item-links">' + links
                     + '</div><p class="doi-status">' + h(status) + '</p></div></article>')
    return html[:start] + "\n      " + "\n      ".join(cards) + "\n    " + html[end:]


def report_robots(reports):
    """Keep only reserved, unpublished report folders off respecting crawlers.

    The public catalogue receives these records only after the verified publication
    gate releases the genuine PDF and associated paper date. Never infer release
    from a reachable PDF URL: an unlisted PDF may already be accessible.
    """
    reserved = {"TR-001": "WCL.pdf", "TR-004": "WCL-NCAS.pdf"}
    by_id = {r["id"]: r for r in reports}
    lines = ["User-agent: *", "Allow: /"]
    for ident, filename in reserved.items():
        report = by_id.get(ident, {})
        path = "/reports/" + ident.lower() + "/"
        published = (len(report.get("paper_date") or "") == 10
                     and bool(valid_date(report["paper_date"]))
                     and SITE.rstrip("/") + path + filename in report.get("pdfs", []))
        if not published:
            lines.append("Disallow: " + path)
    lines.extend(["Sitemap: " + SITE + "sitemap.xml", "Sitemap: " + SITE + "sitemap.txt"])
    return "\n".join(lines) + "\n"


# Category landing pages use the same verified records as the homepage and counts.
PUBLICATION_CATEGORIES = (
    ("conference", "proceedings-article", "Conference papers"),
    ("journal", "journal-article", "Journal papers"),
)


def render_publication_metrics(html, records):
    """Keep static counts and hide categories that contain no verified papers."""
    counts = {"total": len(records)}
    counts.update({kind: sum(r["type"] == record_type for r in records)
                   for kind, record_type, _ in PUBLICATION_CATEGORIES})
    for kind, count in counts.items():
        # Match the opening card tag by its metric ID, not by editable link text.
        tag = "a"  # All count cards link to their corresponding catalogue.
        metric = f'<strong id="metric-{kind}">—</strong>'
        pattern = r'<'+ tag + r'\b[^>]*>(?=' + re.escape(metric) + ')'
        matches = re.findall(pattern, html)
        if len(matches) != 1:
            raise ValueError("Unexpected publication metric markup: " + kind)
        opening = matches[0]
        hidden = ' hidden' if kind != "total" and not count else ''
        html = html.replace(opening + metric, opening[:-1] + hidden + '>' +
                            metric.replace('—', str(count)), 1)
    return html


def publication_catalogue_card(card, record, reports):
    """Reuse homepage content, ensuring the catalogue links to its canonical paper page."""
    doi = record["doi"].casefold()
    detail_url = SITE + publication_path(doi)
    # A technical report may be unlisted while its paper is under review.
    # Only links released through the public report catalogue can be copied.
    public_pdfs = {pdf for report in reports for pdf in report["pdfs"]}
    def released_link(match):
        link = match.group(0)
        href = re.search(r'\bhref="([^"]+)"', link)
        url = urljoin(SITE, href.group(1)) if href else ""
        if "/reports/tr-" in url and url not in public_pdfs:
            return ""
        return link
    card = re.sub(r'<a\b[^>]*>.*?</a>', released_link, card, flags=re.S)
    card = re.sub(r'(<h3>\s*<a href=")[^"]+(")', lambda m: m[1] + h(detail_url, quote=True) + m[2], card, count=1)
    # The publisher link remains present in the action row.
    if '<h3><a href="' + detail_url + '"' not in card:
        raise ValueError("Publication card title link could not be matched: " + doi)
    card = card.replace('<h3>', '<h3 data-recent-target>', 1)
    tag, sep, body = card.partition(">")
    return tag + recent_attrs("Publication", record["published_date"]) + sep + body


def write_catalogue_page(path, title, description, body):
    """Use the same publication cards/year disclosure CSS as the homepage."""
    write_page(path, title, description, '<div class="publication-catalogue">' + body + '</div>',
               extra_style=COMPANION_STYLE)
    file = OUT / path / "index.html"
    page = file.read_text(encoding="utf-8")
    styles = ('<link rel="stylesheet" href="/assets/publication-cards.css">'
              '<link rel="stylesheet" href="/assets/publication-years.css">')
    page = page.replace("</head>", styles + "</head>", 1)
    page = page.replace("</main>", '<script src="/assets/publication-catalogue.js" defer></script></main>', 1)
    file.write_text(page, encoding="utf-8")


def catalogue_card_list(entries, records, archive_count=None):
    """Static cards and native year disclosures; no JavaScript required to read."""
    return ('<div class="pub-list catalogue-publication-list">'
            + group_publications_by_year(entries, records, archive_count=archive_count) + '</div>')


def write_publication_catalogue(entries_by_type, records):
    """Render the all-publications page in nonempty journal/conference sections."""
    body = ('<p>Automatically maintained from verified ORCID and Crossref records. '
            'Categories reflect publisher publication types; metadata alone does not '
            'independently certify peer review.</p>')
    total = sum(len(entries) for entries in entries_by_type.values())
    for kind, record_type, title in reversed(PUBLICATION_CATEGORIES):
        entries = entries_by_type.get(record_type, [])
        if not entries:
            continue
        label = f"View all {title.lower()}"
        body += (
            f'<section aria-labelledby="catalogue-{kind}">'
            '<div class="catalogue-section-heading">'
            f'<h2 id="catalogue-{kind}">Peer-reviewed {title.lower()}</h2>'
            '<p class="companion-actions catalogue-category-link">' + anchor(SITE + f"publications/{kind}/", label) + '</p></div>'
            + catalogue_card_list(entries, records, archive_count=total) + '</section>'
        )
    if not total:
        body += '<p>No verified publications are currently available.</p>'
    write_catalogue_page("publications/", "Publications", "Verified publications by Anuranjan Jha, IIT Mandi.", body)


def write_publication_categories(entries_by_type, records, paths):
    """Build category-only pages; archive only when that category exceeds 20."""
    for kind, record_type, title in PUBLICATION_CATEGORIES:
        entries = entries_by_type.get(record_type, [])
        if not entries:
            continue
        path = f"publications/{kind}/"
        description = f"Verified {title.lower()} by Anuranjan Jha, IIT Mandi."
        return_link = ('<p class="companion-actions catalogue-return">'
                       + anchor(SITE + "publications/", "All publications") + '</p>')
        body = return_link + catalogue_card_list(entries, records) + return_link
        title = "Peer-reviewed " + title.lower()
        write_catalogue_page(path, title, description, body)
        file = OUT / path / "index.html"
        page = file.read_text(encoding="utf-8")
        file.write_text(page.replace("</head>", companion_social(path, title, description) + "</head>", 1), encoding="utf-8")
        paths.append(path)


# Publication companion enhancements. All sources here are existing verified public
# records. This is deliberately downstream of the publication and report release
# gates; it never creates publications, changes report PDFs or registers DOIs.
COMPANION_STYLE = """
.companion-list{list-style:none;padding:0;margin:1.25rem 0}
.companion-list>li{border-bottom:1px solid var(--acad-border,#dbe4e8);padding:1.1rem 0;margin:0}
.companion-list [data-recent-target]{font-weight:650;line-height:1.5}
.companion-actions{display:flex;align-items:center;flex-wrap:wrap;gap:.55rem;margin:1rem 0}
.companion-actions>a,.companion-copy{display:inline-flex;align-items:center;min-height:40px;padding:7px 12px;border:1px solid var(--acad-border,#dbe4e8);border-radius:6px;background:var(--acad-surface,#fff);color:var(--acad-link,#07666f);font:600 .9rem/1.4 system-ui,sans-serif;text-decoration:none;cursor:pointer}
.companion-actions>a:hover,.companion-copy:hover{border-color:var(--acad-link,#07666f);text-decoration:underline}
.companion-block{padding:1rem 1.2rem;border:1px solid var(--acad-border,#dbe4e8);border-radius:8px;margin:1rem 0 1.5rem;background:var(--acad-surface,#fff)}
.companion-block h2{margin-top:0}.companion-block li{margin-bottom:.5rem}
.companion-copy[hidden],#research-code[hidden],.publication-metrics>div[hidden]{display:none!important}
@media(max-width:600px){.companion-actions>a,.companion-copy{min-height:44px}.companion-block{padding:1rem}}
@media(prefers-reduced-motion:reduce){.companion-actions>*{transition:none!important}}
"""
# These short scope statements paraphrase the already public paper titles and
# research descriptions; they are not abstracts, performance claims or new results.
PAPER_SCOPE = {
    "10.1109/pimrc69400.2026.11711672": "Detection and reflecting-surface phase optimization for IRS-assisted ambient backscatter communication with a correlated ambient source.",
    "10.1109/spcom71105.2026.11622949": "Signal detection in ambient backscatter communication with a multi-antenna tag-reader pair and a correlated ambient source.",
    "10.1109/eucnc/6gsummit63408.2025.11036936": "Optimal detection for ambient backscatter communication with correlated RF source signals. The optional research companion illustrates covariance-aware likelihood-ratio detection and compares it with energy detection under explicitly stated illustrative assumptions.",
    "10.1109/ants63515.2024.10898371": "Detection at a multi-antenna reader in ambient backscatter communication with a correlated RF source.",
}
COPY_CITATION = """<script>(()=>{const b=document.getElementById('companion-copy'),p=document.getElementById('companion-citation'),s=document.getElementById('companion-copy-status');if(!b||!p||!s)return;b.hidden=false;b.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(p.textContent);s.textContent='BibTeX copied.';}catch(_){const r=document.createRange();r.selectNodeContents(p);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(r);s.textContent='BibTeX selected. Copy the text using your keyboard.';}});})();</script>"""


def companion_title(title):
    return re.sub(r"\bsystems$", "system", " ".join(re.findall(r"[\w]+", title.casefold())))


def companion_authors(authors):
    if isinstance(authors, str):
        authors = re.split(r"\s*,\s*|\s+and\s+", re.sub(r",\s*and\s+", ", ", authors))
    return tuple(" ".join(re.findall(r"[\w]+", a.casefold())) for a in authors if a.strip())


def companion_match(paper, report):
    # No fuzzy title similarity or authorship inference. Only released catalogue
    # records are passed here, and a known associated-paper date must agree.
    date = report.get("paper_date", "")
    return (bool(date) and date.startswith(paper["published_date"])
            and companion_title(paper["title"]) == companion_title(report["title"])
            and companion_authors(paper["authors"]) == companion_authors(report["authors"]))


def companion_social(path, title, description, article=None):
    url = SITE + path
    values = {"og:title": title + " | Anuranjan Jha", "og:description": description,
              "og:url": url, "og:type": "article" if article else "website",
              "og:site_name": "Anuranjan Jha | Academic Homepage",
              "og:image": "https://avatars.githubusercontent.com/u/94883810?v=4"}
    tags = "".join('<meta property="' + key + '" content="' + h(value, quote=True) + '">' for key, value in values.items())
    tags += "".join(tag_meta(key, value) for key, value in
                    (("twitter:card", "summary"), ("twitter:title", values["og:title"]),
                     ("twitter:description", description), ("twitter:image", values["og:image"])))
    if article:
        schema = {"@context": "https://schema.org", "@graph": [article]}
        tags += '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c") + '</script>'
    return tags


def enhance_companions(records, reports, html):
    # Read only the public research-code feed already generated by public_code().
    code = json.loads((RES / "research-code.json").read_text(encoding="utf-8"))
    repos = code["repositories"] if code.get("status") == "checked" else []
    if not repos:
        html = html.replace('class="research-extras" id="research-code"', 'class="research-extras" id="research-code" hidden', 1)
    # Empty categories return automatically when the next verified record arrives.
    html = render_publication_metrics(html, records)
    html = html.replace("</head>", "<style>" + COMPANION_STYLE + "</style></head>", 1)

    # Existing curated links are used as the authority for author-hosted paper
    # PDFs and the reviewed explainer. Never label a technical report as the paper.
    cards = {m.group(1).casefold(): m.group(0) for m in re.finditer(
        r'<article class="publication"[^>]*\bdata-doi="([^"]+)"[^>]*>.*?</article>', html, re.S)}
    for r in records:
        path = publication_path(r["doi"])
        paper_file = OUT / path / "index.html"
        page = paper_file.read_text(encoding="utf-8")
        card = cards.get(r["doi"].casefold(), "")
        urls = links_in(card).urls
        official = []
        for url in urls:
            parsed = urlsplit(url)
            if parsed.scheme == "https" and parsed.hostname == "ieeexplore.ieee.org" and re.fullmatch(r"/document/\d+/?", parsed.path):
                official.append((url, "IEEE Xplore"))
            elif parsed.scheme == "https" and parsed.hostname == "faculty.iitmandi.ac.in" and parsed.path.startswith("/~adarsh/Publications/") and parsed.path.lower().endswith(".pdf"):
                official.append((url, "Author-hosted paper PDF"))
        related = [report for report in reports if companion_match(r, report)]
        # An ambiguous match remains unlinked; a report can only be associated
        # when exactly one paper and exactly one public report match.
        related = [report for report in related if sum(companion_match(p, report) for p in records) == 1] if len(related) == 1 else []
        resources = [(SITE + report["path"], report["id"] + " — Technical report") for report in related]
        if r["doi"].casefold() == "10.1109/eucnc/6gsummit63408.2025.11036936" and Path("scripts/eucnc-2025-explainer.html").is_file():
            resources.append((SITE + "research-explainers/eucnc-2025/", "Optional research explainer"))
        topic = "paper-" + path.strip("/").rsplit("/", 1)[-1][2:]
        resources.extend((repo["url"], "Research code: " + repo["name"]) for repo in repos
                         if topic in repo.get("paper_topics", []))
        scope = PAPER_SCOPE.get(r["doi"].casefold())
        desc = ", ".join(r["authors"]) + " · " + r["venue"] + " · " + r["published_date"]
        detail = '<div class="companion-actions">' + "".join(anchor(u, label) for u, label in official) + '</div>' if official else ""
        if scope:
            detail += '<section class="companion-block"><h2>Research scope</h2><p>' + h(scope) + '</p></section>'
        if resources:
            detail += '<section class="companion-block"><h2>Related research resources</h2><ul>' + "".join('<li>' + anchor(u, label) + '</li>' for u, label in resources) + '</ul></section>'
        detail += '<div class="companion-actions"><a href="' + SITE + 'publications/">All publications</a><button class="companion-copy" id="companion-copy" type="button" hidden>Copy BibTeX</button><span id="companion-copy-status" role="status"></span></div>'
        page = page.replace('<h2>BibTeX</h2><pre>', detail + '<h2>BibTeX</h2><pre id="companion-citation">', 1)
        article = scholarly_metadata([r])["@graph"][-1]
        article["mainEntityOfPage"] = SITE + path
        page = page.replace("</head>", companion_social(path, r["title"], desc, article) + "<style>" + COMPANION_STYLE + "</style></head>", 1)
        page = page.replace("</main>", COPY_CITATION + "</main>", 1)
        paper_file.write_text(page, encoding="utf-8")
        # Make individual canonical landing pages reachable from the home cards.
        if card and SITE + path not in card:
            changed = card.replace('<div class="item-links">', '<div class="item-links">' + anchor(SITE + path, "Publication details ↗"), 1)
            html = html.replace(card, changed, 1)
    for report in reports:
        path = report["path"]
        file = OUT / path / "index.html"
        page = file.read_text(encoding="utf-8")
        matching = [r for r in records if companion_match(r, report)]
        if len(matching) == 1 and sum(companion_match(matching[0], other) for other in reports) == 1:
            r = matching[0]
            detail = '<section class="companion-block"><h2>Associated published paper</h2><p>' + anchor(SITE + publication_path(r["doi"]), r["title"]) + '</p><p>' + anchor(doi_url(r["doi"]), "Publisher record / existing DOI") + '</p></section>'
            page = page.replace("</main>", detail + "</main>", 1)
        desc = report["id"] + " · " + report["authors"] + " · Technical report"
        page = page.replace("</head>", companion_social(path, report["title"], desc) + "<style>" + COMPANION_STYLE + "</style></head>", 1)
        file.write_text(page, encoding="utf-8")
    for path, title, desc in (("publications/", "Publications", "Verified publications by Anuranjan Jha, IIT Mandi."),
                               ("technical-reports/", "Technical reports", "Public technical reports by Anuranjan Jha and collaborators.")):
        file = OUT / path / "index.html"
        page = file.read_text(encoding="utf-8")
        if path == "technical-reports/":
            page = page.replace("<ul><li", '<ul class="companion-list"><li', 1)
        style = "<style>" + COMPANION_STYLE + "</style>" if path == "technical-reports/" else ""
        page = page.replace("</head>", companion_social(path, title, desc) + style + "</head>", 1)
        file.write_text(page, encoding="utf-8")
    return html


def discovery_pages(records, html):
    reports = catalogue_reports()
    (OUT / "robots.txt").write_text(report_robots(reports), encoding="utf-8")
    html = static_reports(html, reports)
    # Remove obsolete generated report detail pages from the build output only.
    allowed = {r["id"].lower() for r in reports}
    for page in (OUT / "technical-reports").glob("tr-*/index.html"):
        if re.fullmatch(r"tr-\d{3,}", page.parent.name) and page.parent.name not in allowed:
            page.unlink()
    citations = bibliography(records)["citations"]
    paths = ["", "publications/", "technical-reports/"]
    rep_list = []
    pub_by_type = {record_type: [] for _, record_type, _ in PUBLICATION_CATEGORIES}
    homepage_cards = {m.group(1).casefold(): m.group(0) for m in re.finditer(
        r'<article class="publication"[^>]*\bdata-doi="([^"]+)"[^>]*>.*?</article>', html, re.S)}

    for r in sorted(records, key=lambda r: (r["published_date"], r["doi"]), reverse=True):
        path = publication_path(r["doi"])
        paths.append(path)
        authors = ", ".join(r["authors"])
        date = r["published_date"]
        publisher = doi_url(r["doi"])
        desc = authors + " · " + r["venue"] + " · " + date
        body = '<p>' + h(authors) + '</p><p class="muted">' + h(r["venue"]) + ' · ' + h(date) + '</p><p>' + anchor(publisher, "Publisher record / existing DOI") + '</p><h2>BibTeX</h2><pre>' + h(citations[r["doi"]]["bibtex"]) + '</pre>'
        meta = [("citation_title", r["title"]), *[("citation_author", a) for a in r["authors"]], ("citation_publication_date", date.replace("-", "/")), ("citation_doi", r["doi"]),
                ("citation_journal_title" if r["type"] == "journal-article" else "citation_conference_title", r["venue"])]
        write_page(path, r["title"], desc, body, meta)
        if r["type"] in pub_by_type:
            pub_by_type[r["type"]].append(publication_catalogue_card(homepage_cards[r["doi"].casefold()], r, reports))
    write_publication_catalogue(pub_by_type, records)
    write_publication_categories(pub_by_type, records, paths)
    for r in reports:
        paths.append(r["path"])
        desc = r["id"] + (" · " + r["authors"] if r["authors"] else "") + (" · Associated paper date: " + r["paper_date"] if r["paper_date"] else "") + (" · First archived: " + r["date"] if r["date"] else "")
        body = '<p>' + h(r["authors"]) + '</p><p class="muted">' + h(desc) + '</p><p>Technical report / supplementary material. An archive identifier is not a publication DOI.</p><ul>' + ''.join('<li>' + anchor(pdf, "PDF: " + unquote(urlsplit(pdf).path.rsplit("/", 1)[-1])) + '</li>' for pdf in r["pdfs"]) + '</ul><p>' + anchor(ARCHIVE, "Original report archive") + '</p>'
        write_page(r["path"], r["title"], desc, body)
        rep_list.append('<li' + recent_attrs("Technical report", r["date"]) + '><span data-recent-target>' + anchor(SITE + r["path"], r["id"] + ": " + r["title"]) + '</span><br><small>' + h(desc) + '</small></li>')
    write_page("technical-reports/", "Technical reports", "Public technical reports and supplementary material by Anuranjan Jha and collaborators.", '<p>Automatically synchronized with the ' + anchor(ARCHIVE, "original report archive") + '. Existing PDF addresses are unchanged.</p><ul>' + ''.join(rep_list) + '</ul>')
    news_path = OUT / "research-news.json"
    if not news_path.is_file():
        news_path = Path("research-news.json")
    news = json.loads(news_path.read_text(encoding="utf-8"))
    if news.get("orcid") != ORCID or news.get("identity") != "Anuranjan Jha":
        raise ValueError("Unverified news source")
    atom = "http://www.w3.org/2005/Atom"
    ET.register_namespace("atom", atom)
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    for key, val in (("title", "Anuranjan Jha — Research updates"), ("link", SITE), ("description", "Verified publications, public technical reports and research news."), ("language", "en")):
        ET.SubElement(channel, key).text = val
    ET.SubElement(channel, "{"+atom+"}link", {"href": SITE+"rss.xml", "rel": "self", "type": "application/rss+xml"})
    items = rss_items(news, records, reports)
    for category, title, url, date, desc, guid, permalink in items:
        item = ET.SubElement(channel, "item")
        for key, val in (("title", title), ("link", url), ("category", category), ("description", (date + " · " if date else "") + desc)):
            ET.SubElement(item, key).text = val
        ET.SubElement(item, "guid", isPermaLink="true" if permalink else "false").text = guid
        if valid_date(date) and len(date) == 10:
            ET.SubElement(item, "pubDate").text = format_datetime(dt.datetime.combine(dt.date.fromisoformat(date), dt.time(), tzinfo=dt.timezone.utc), usegmt=True)
    ET.ElementTree(rss).write(OUT / "rss.xml", encoding="utf-8", xml_declaration=True)
    build_time = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    write_research_updates(items, build_time)
    paths.append("research-updates/")
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    # Canonical HTML, public RSS feed, report PDFs and the existing CV. The reviewed explainer
    # is generated by the next build step; drafts and empty report slots are excluded.
    urls = {SITE + path for path in paths + ["reports/", "research-explainers/", "resources/Anuranjan-Jha-CV.pdf", "rss.xml"]}
    if Path("scripts/eucnc-2025-explainer.html").is_file():
        urls.add(SITE + "research-explainers/eucnc-2025/")
    urls.update(pdf for report in reports for pdf in report["pdfs"])
    for url in sorted(urls):
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
    ET.ElementTree(sitemap).write(OUT / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    # Google supports UTF-8 text sitemaps (one absolute URL per line).
    # Derive from the identical verified URL set, not a second manual catalogue.
    plain_sitemap = OUT / "sitemap.txt"
    plain_sitemap.write_text("\n".join(sorted(urls)) + "\n", encoding="utf-8")
    xml_urls = indexnow_sitemap((OUT / "sitemap.xml").read_bytes())
    plain_urls = plain_sitemap.read_text(encoding="utf-8").splitlines()
    if len(plain_urls) != len(urls) or set(plain_urls) != urls or xml_urls != urls:
        raise RuntimeError("XML and plain-text sitemap URL sets do not match")
    print(f"Sitemap validation: {len(plain_urls)} identical, unique canonical URLs in XML and text formats.")
    for path in paths:
        if not (OUT / path / "index.html").is_file():
            raise RuntimeError("Missing discovery page: " + path)
    ET.parse(OUT / "rss.xml")
    ET.parse(OUT / "sitemap.xml")
    footer = '<p><a href="/publications/">Publication pages</a> · <a href="/technical-reports/">Technical report pages</a> · <a href="/research-updates/">Research Updates &amp; RSS</a> · <a href="/rss.xml">RSS research feed</a></p>'
    footer += f'<p>Last updated: <time datetime="{build_time.isoformat(timespec="seconds")}">{build_time.strftime("%d %b %Y, %H:%M IST")}</time></p>'
    if html.count('</footer>') != 1:
        raise ValueError("Unexpected homepage footer")
    html = html.replace('</div></footer>', footer + '</div></footer>', 1)
    html = html.replace('</head>', '<link rel="alternate" type="application/rss+xml" title="Research updates" href="/rss.xml">\n</head>', 1)
    print(f"Discovery: {len(records)} publication pages, {len(reports)} report pages, {len(items)} RSS items and {len(urls)} sitemap URLs.")
    return enhance_companions(records, reports, html)


# IndexNow is a public site-ownership proof, not an account credential.
# Only previously deployed canonical URLs from the verified sitemap may be notified.
INDEXNOW_KEY = "44576749c0924233ac6d0ebbadc68daa"
INDEXNOW_HOST = "anuranjan-jha.github.io"
INDEXNOW_STATE = "resources/indexnow-notifications.json"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"


def indexnow_fetch(url, limit):
    with request(url, headers={"Cache-Control": "no-cache"}, timeout=12) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("IndexNow input exceeds the size limit")
    return raw


def indexnow_public_url(url):
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc == INDEXNOW_HOST
            and not parsed.query and not parsed.fragment and url.startswith(SITE))


def indexnow_sitemap(raw):
    root = ET.fromstring(raw)
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    if root.tag != ns + "urlset":
        raise ValueError("Unexpected sitemap format")
    return {n.text for n in root.findall(ns + "url/" + ns + "loc")
            if indexnow_public_url(n.text)}


def indexnow_notifications():
    """Notify Bing/IndexNow of newly published URLs once, on the next existing build.

    The live sitemap is intersected with today's verified sitemap so draft reports,
    unrelated domains and not-yet-deployed pages are never submitted. The public
    ledger records accepted URLs, never indexing status or confidential information.
    Notification failures do not prevent the academic website from deploying.
    """
    key_name = INDEXNOW_KEY + ".txt"
    key_url = SITE + key_name
    (OUT / key_name).write_text(INDEXNOW_KEY, encoding="utf-8")
    state_file = OUT / INDEXNOW_STATE
    notified = set()
    status = "awaiting_key_deployment"
    try:
        current = indexnow_sitemap((OUT / "sitemap.xml").read_bytes())
        try:
            previous = json.loads(indexnow_fetch(SITE + INDEXNOW_STATE, 2_000_000))
            if (previous.get("host") != INDEXNOW_HOST or previous.get("version") != 1
                    or not isinstance(previous.get("notified"), list)):
                raise ValueError("Invalid IndexNow notification ledger")
            notified = {u for u in previous["notified"] if indexnow_public_url(u) and u in current}
        except HTTPError as exc:
            if exc.code != 404:
                raise
        # A fresh key must first be successfully deployed and publicly readable.
        if indexnow_fetch(key_url, 256).decode("utf-8").strip() != INDEXNOW_KEY:
            raise ValueError("IndexNow ownership key not yet publicly verified")
        live = indexnow_sitemap(indexnow_fetch(SITE + "sitemap.xml", 2_000_000))
        eligible = current & live
        new = sorted(eligible - notified)[:100]
        status = "no_new_public_urls"
        if new:
            # Notify relevant index pages again only when a new paper/report exists.
            related = set()
            if any(urlsplit(u).path.startswith("/publications/p-") for u in new):
                related.update([SITE, SITE + "publications/", SITE + "research-updates/"])
            if any(re.fullmatch(r"/technical-reports/tr-\d+/", urlsplit(u).path)
                   or re.fullmatch(r"/reports/tr-\d+/[^/]+\.pdf", urlsplit(u).path, re.I) for u in new):
                related.update([SITE, SITE + "technical-reports/", SITE + "reports/", SITE + "research-updates/"])
            candidates = sorted(set(new) | (related & eligible))
            with ThreadPoolExecutor(max_workers=4) as pool:
                checks = list(pool.map(check_remote, candidates))
            # Submit only URLs confirmed to exist publicly.
            valid = [url for url, result in zip(candidates, checks) if result[0] == "ok"]
            if not (set(valid) & set(new)):
                status = "public_urls_not_yet_reachable"
            else:
                body = json.dumps({"host": INDEXNOW_HOST, "key": INDEXNOW_KEY,
                                   "keyLocation": key_url, "urlList": valid}).encode("utf-8")
                req = Request(INDEXNOW_ENDPOINT, data=body, method="POST",
                              headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": USER_AGENT})
                with urlopen(req, timeout=20) as response:
                    code = response.status
                if code not in (200, 202):
                    raise ValueError("Unexpected IndexNow response: " + str(code))
                notified.update(valid)
                status = "accepted" if code == 200 else "accepted_pending_key_validation"
                print(f"IndexNow: HTTP {code}; {len(valid)} public URL notifications accepted (not an indexing guarantee).")
    except HTTPError as exc:
        status = "awaiting_key_deployment" if exc.code == 404 else "retry_on_next_build"
        print(f"IndexNow: HTTP {exc.code}; notification deferred, deployment continues.")
    except (OSError, ValueError, TypeError, AttributeError, ET.ParseError, URLError) as exc:
        status = "retry_on_next_build"
        print(f"IndexNow: notification deferred ({type(exc).__name__}); deployment continues.")
    write_json(state_file, {"version": 1, "host": INDEXNOW_HOST, "status": status,
                            "notified": sorted(notified)})
    print(f"IndexNow: {status}; {len(notified)} accepted public URLs retained in notification ledger.")


def main():
    records = records_from(json.loads(Path("publications.json").read_text(encoding="utf-8")))
    cv = RES / "Anuranjan-Jha-CV.pdf"
    cv_hash = hashlib.sha256(cv.read_bytes()).hexdigest()
    code = public_code()
    write_json(RES / "research-code.json", code)
    write_json(RES / "citations.json", bibliography(records))
    index = OUT / "index.html"
    html = index.read_text(encoding="utf-8")
    metadata = json.dumps(scholarly_metadata(records), ensure_ascii=False).replace("<", "\\u003c")
    if html.count("</head>") != 1:
        raise ValueError("Unexpected website head")
    schema_tag = '<script id="academic-structured-data" type="application/ld+json">' + metadata + '</script>'
    marker = r'<script id="academic-structured-data" type="application/ld\+json">[\s\S]*?</script>'
    if re.search(marker, html):
        html, count = re.subn(marker, lambda _: schema_tag, html)
        if count != 1:
            raise ValueError("Duplicate academic structured data")
    else:
        html = html.replace("</head>", schema_tag + "\n</head>", 1)
    html = static_publications(html, records)
    html = static_activity_years(html)
    news = json.loads(Path("research-news.json").read_text(encoding="utf-8"))
    html = render_training(html, news.get("training_credentials", []))
    html = render_undergraduate_distinction(html)
    html = discovery_pages(records, html)
    index.write_text(html, encoding="utf-8")
    monitor_links(html, records, code["repositories"])
    indexnow_notifications()
    if hashlib.sha256(cv.read_bytes()).hexdigest() != cv_hash:
        raise RuntimeError("CV bytes changed during site enhancement")
    for path in (RES / "citations.json", RES / "research-code.json", OUT / "sitemap.xml", OUT / "sitemap.txt", OUT / "robots.txt", OUT / "rss.xml"):
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Missing site resource: {path}")
    print(f"Site extras: {len(records)} verified BibTeX entries, {len(code['repositories'])} opted-in public repositories, structured metadata and sitemap; CV bytes unchanged.")


if __name__ == "__main__":
    main()
