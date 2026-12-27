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
                              "language": str(r.get("language") or "")[:40]})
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
    person = {"@type": "Person", "@id": person_id, "name": "Anuranjan Jha", "url": SITE,
              "jobTitle": "Ph.D. Research Scholar",
              "affiliation": {"@type": "CollegeOrUniversity", "name": "Indian Institute of Technology Mandi"},
              "sameAs": ["https://orcid.org/" + ORCID, "https://scholar.google.com/citations?user=zMdhWm8AAAAJ",
                         "https://ieeexplore.ieee.org/author/37085521752", PUBLIC_PROFILE,
                         "https://www.linkedin.com/in/anuranjanjha/"],
              "knowsAbout": ["Wireless communications", "Statistical signal processing", "Ambient backscatter communication",
                             "Multi-antenna systems", "Reconfigurable intelligent surfaces"]}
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
    return {"@context": "https://schema.org", "@graph": [person, {"@type": "WebSite", "@id": SITE + "#website", "url": SITE,
                                                              "name": "Anuranjan Jha | Academic Homepage", "author": {"@id": person_id}}, *articles]}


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
    for href in parser.urls + [doi_url(r["doi"]) for r in records] + [r["url"] for r in repos]:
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
        reports.append({"id": rid, "title": title, "authors": authors, "pdfs": sorted(set(pdfs)), "date": date,
                        "path": "technical-reports/" + rid.lower() + "/"})
    # Never replace the known live catalogue with an empty or partial response.
    if not {"TR-001", "TR-002", "TR-003"}.issubset(seen):
        raise ValueError("Existing public report entries were not returned; preserving previous deployment")
    return sorted(reports, key=lambda r: (r["date"], int(r["id"][3:])), reverse=True)


def anchor(url, text):
    return '<a href="' + h(url, quote=True) + '">' + h(text) + '</a>'


def tag_meta(name, text):
    return '<meta name="' + h(name, quote=True) + '" content="' + h(str(text), quote=True) + '">'


def write_page(path, title, description, body, meta=()):
    url = SITE + path
    dest = OUT / path / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    style = """*{box-sizing:border-box}body{margin:0;background:#fcfcfa;color:#172c3a;font:16px/1.65 system-ui,sans-serif}header{background:#102c3d;color:white;padding:18px 24px}nav,main,footer{max-width:900px;margin:auto}nav{display:flex;gap:20px;flex-wrap:wrap}nav a{color:white}main{padding:35px 24px 60px}h1{font:2rem/1.25 Georgia,serif;margin:15px 0 20px}h2{font:1.3rem Georgia,serif}a{color:#075b5b;text-underline-offset:3px}ul{padding-left:22px}li{margin-bottom:20px}small,.muted{color:#566a73}pre{white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid #dce6e7;padding:16px;background:#eef5f4;border-radius:8px}footer{padding:20px 24px;border-top:1px solid #dce6e7}a:focus-visible{outline:3px solid #087a78} @media(max-width:600px){h1{font-size:1.65rem}nav{gap:12px}}"""
    nav = "".join(anchor(SITE + p, label) for p, label in (("", "Anuranjan Jha"), ("publications/", "Publications"), ("technical-reports/", "Technical reports"), ("rss.xml", "RSS")))
    dest.write_text('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                    + '<title>' + h(title) + ' | Anuranjan Jha</title>' + tag_meta("description", description)
                    + '<link rel="canonical" href="' + h(url, quote=True) + '">'
                    + '<link rel="alternate" type="application/rss+xml" title="Research updates" href="' + SITE + 'rss.xml">'
                    + ''.join(tag_meta(key, value) for key, value in meta if value)
                    + '<style>' + style + '</style></head><body><header><nav aria-label="Site navigation">' + nav + '</nav></header><main>'
                    + '<h1>' + h(title) + '</h1>' + body + '</main><footer>' + anchor(SITE, "Academic homepage")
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
        items.append(("Technical report", r["title"], url, r["date"], r["id"] + " · " + r["authors"], url, True))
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


def discovery_pages(records, html):
    reports = catalogue_reports()
    citations = bibliography(records)["citations"]
    paths = ["", "publications/", "technical-reports/"]
    pub_list, rep_list = [], []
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
        pub_list.append('<li>' + anchor(SITE + path, r["title"]) + '<br><small>' + h(desc) + '</small></li>')
    write_page("publications/", "Publications", "Verified publications by Anuranjan Jha, IIT Mandi.", '<p>Automatically maintained from verified ORCID and Crossref records.</p><ul>' + ''.join(pub_list) + '</ul>')
    for r in reports:
        paths.append(r["path"])
        desc = r["id"] + (" · " + r["authors"] if r["authors"] else "") + (" · First archived: " + r["date"] if r["date"] else "")
        body = '<p>' + h(r["authors"]) + '</p><p class="muted">' + h(desc) + '</p><p>Technical report / supplementary material. An archive identifier is not a publication DOI.</p><ul>' + ''.join('<li>' + anchor(pdf, "PDF: " + unquote(urlsplit(pdf).path.rsplit("/", 1)[-1])) + '</li>' for pdf in r["pdfs"]) + '</ul><p>' + anchor(ARCHIVE, "Original report archive") + '</p>'
        write_page(r["path"], r["title"], desc, body)
        rep_list.append('<li>' + anchor(SITE + r["path"], r["id"] + ": " + r["title"]) + '<br><small>' + h(desc) + '</small></li>')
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
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    # List only valid public HTML landing pages and the original report catalogue.
    for path in sorted(set(paths + ["reports/"])):
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = SITE + path
    ET.ElementTree(sitemap).write(OUT / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    for path in paths:
        if not (OUT / path / "index.html").is_file():
            raise RuntimeError("Missing discovery page: " + path)
    ET.parse(OUT / "rss.xml")
    ET.parse(OUT / "sitemap.xml")
    footer = '<p><a href="/publications/">Publication pages</a> · <a href="/technical-reports/">Technical report pages</a> · <a href="/rss.xml">RSS research feed</a></p>'
    build_time = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    footer += f'<p>Last updated: <time datetime="{build_time.isoformat(timespec="seconds")}">{build_time.strftime("%d %b %Y, %H:%M IST")}</time></p>'
    if html.count('</footer>') != 1:
        raise ValueError("Unexpected homepage footer")
    html = html.replace('</div></footer>', footer + '</div></footer>', 1)
    html = html.replace('</head>', '<link rel="alternate" type="application/rss+xml" title="Research updates" href="/rss.xml">\n</head>', 1)
    print(f"Discovery: {len(records)} publication pages, {len(reports)} report pages, {len(items)} RSS items and {len(paths)+1} sitemap URLs.")
    return html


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
    html = html.replace("</head>", '<script id="academic-structured-data" type="application/ld+json">' + metadata + '</script>\n</head>', 1)
    html = discovery_pages(records, html)
    index.write_text(html, encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " + SITE + "sitemap.xml\n", encoding="utf-8")
    monitor_links(html, records, code["repositories"])
    if hashlib.sha256(cv.read_bytes()).hexdigest() != cv_hash:
        raise RuntimeError("CV bytes changed during site enhancement")
    for path in (RES / "citations.json", RES / "research-code.json", OUT / "sitemap.xml", OUT / "robots.txt"):
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Missing site resource: {path}")
    print(f"Site extras: {len(records)} verified BibTeX entries, {len(code['repositories'])} opted-in public repositories, structured metadata and sitemap; CV bytes unchanged.")


if __name__ == "__main__":
    main()
