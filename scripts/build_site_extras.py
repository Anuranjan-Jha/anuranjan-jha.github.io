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
            elif not (OUT / unquote(u.path.lstrip("/"))).is_file():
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
    index.write_text(html, encoding="utf-8")
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + escape(SITE) + '</loc></url></urlset>\n', encoding="utf-8")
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
