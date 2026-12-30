#!/usr/bin/env python3
"""Public research news. Only allowlisted institutional records and validated publications.
No social-media scraping, credentials, submission-status inference, or DOI writes.
"""
import datetime as dt
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from build_academic_resources import records_from, doi_url
from academic_credentials import sync_training

IDENTITY = "Anuranjan Jha"
ORCID = "0009-0007-7657-2389"
ADVISOR = "https://faculty.iitmandi.ac.in/~adarsh/"
LAB = "https://infocomm.iitmandi.ac.in/announcements.html"
AWARDS = "https://infocomm.iitmandi.ac.in/awards.html"
PROFILE = "https://anuranjan-jha.github.io/"
LINKEDIN = "https://www.linkedin.com/in/anuranjanjha/"
SOURCES = {ADVISOR: "IIT Mandi faculty news", LAB: "InfoComm Lab announcements", AWARDS: "InfoComm Lab awards", PROFILE+"#news": "Previously approved academic profile", PROFILE+"#awards": "Previously approved academic profile", LINKEDIN: "Public LinkedIn profile"}
CATEGORIES = {"Publication", "Award", "Talk", "Conference", "Achievement"}
OUT = Path("research-news.json")
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
NAME = r"(?:(?:Mr|Dr)\.?\s+)?Anuranjan Jha\b"
VOID = set("area base br col embed hr img input link meta param source track wbr".split())

def clean(value):
    return " ".join(str(value or "").split())

class Node:
    def __init__(self, tag, attrs=()):
        self.tag, self.attrs, self.items = tag, dict(attrs), []
    def all(self, tag=None, cls=None):
        for child in self.items:
            if isinstance(child, Node):
                if (tag is None or child.tag == tag) and (cls is None or cls in child.attrs.get("class", "").split()):
                    yield child
                yield from child.all(tag, cls)
    def text(self):
        if self.tag in {"script", "style", "svg"}:
            return ""
        return clean(" ".join(c.text() if isinstance(c, Node) else c for c in self.items))
    def first(self, tag=None, cls=None):
        return next(self.all(tag, cls), None)

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs)
        self.stack[-1].items.append(n)
        if tag not in VOID:
            self.stack.append(n)
    def handle_startendtag(self, tag, attrs):
        self.stack[-1].items.append(Node(tag, attrs))
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break
    def handle_data(self, data):
        self.stack[-1].items.append(data)

def tree(raw):
    p = Parser()
    p.feed(raw)
    return p.root

def fetch(url):
    req = Request(url, headers={"User-Agent": "AnuranjanJhaAcademicWebsite/1.0 (public academic news)", "Accept": "text/html"})
    with urlopen(req, timeout=20) as res:
        final, expected = urlparse(res.geturl()), urlparse(url)
        if final.scheme != "https" or final.hostname != expected.hostname or final.path.rstrip("/") != expected.path.rstrip("/"):
            raise ValueError("Source redirected outside allowlist")
        if "text/html" not in res.headers.get("Content-Type", "").lower():
            raise ValueError("Unexpected source response")
        raw = res.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Source is unexpectedly large")
        return tree(raw.decode(res.headers.get_content_charset() or "utf-8", errors="replace"))

def safe_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", value):
        return ""
    try:
        p = [int(x) for x in value.split("-")]
        d = dt.date(*(p + [1]*(3-len(p))))
        return value if dt.date(2000,1,1) <= d <= dt.date.today() else ""
    except ValueError:
        return ""

def safe_title(t):
    t = clean(t).strip(" .,:;!–—")
    if not 4 <= len(t) <= 240 or re.search(r"https?://|@|\b(?:password|private|confidential|under review|submitted|unpublished|pending|nominated|not awarded|will receive)\b", t, re.I) or re.search(r"\d{9,}", t):
        return ""
    return t

def event_key(s):
    for known in ("PIMRC", "SPCOM", "EuCNC", "ANTS", "WTSA", "IMC"):
        if re.search(r"\b" + known + r"\b", s, re.I):
            return known.lower()
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\b20\d{2}\b", "", s.lower()))

def entry(category, date, title, source, key=None):
    date, title = safe_date(date), safe_title(title)
    if not date or not title or category not in CATEGORIES:
        return None
    label = "ORCID / Crossref" if category == "Publication" and source.startswith("https://doi.org/10.") else SOURCES.get(source)
    if not label:
        return None
    unique = key or category + "|" + date[:4] + "|" + re.sub(r"[^a-z0-9]", "", title.lower())
    return {"id": hashlib.sha256(unique.encode()).hexdigest()[:20], "category": category, "date": date, "title": title, "source_url": source, "source": label}

def event_links(node):
    events = []
    for a in node.all("a"):
        name = safe_title(a.text())
        u = urlparse(a.attrs.get("href", ""))
        if name and u.scheme == "https" and u.hostname and not any(x in u.hostname for x in ("linkedin.com", "researchgate.net", "facebook.com", "twitter.com")) and re.search(r"IEEE|EuCNC|IIT|IISc|conference|congress|forum|symposium|seminar|workshop|summit|assembly|research fair|research scholar", name, re.I):
            events.append(name)
    return events

def news_record(date, body, node, source):
    """Strict subject/verb matching. Never assign someone else's award, infer a talk from authorship, or announce accepted/submitted work."""
    raw_body = clean(body).rstrip(" .!🎉🏆🎓")
    if re.fullmatch(r"Congratulations to "+NAME+r"(?:, PhD scholar under Dr\.? Adarsh Patel,)? on successfully defending (?:his|their) PhD thesis", raw_body, re.I):
        r = entry("Achievement", date, "Successfully defended PhD thesis", source, "defence|"+date[:4])
        return [r] if r else []
    body = re.split(r"\bCongr(?:a)?tulations?\b", raw_body, maxsplit=1, flags=re.I)[0].strip()
    body = body.rstrip(" .!🎉🏆🎓")
    if re.search(r"\b(?:accepted|submitted|under review|will be|will receive|nominated|nomination|shortlisted|not received|not awarded|private|confidential)\b", body, re.I):
        return []
    single = re.match("^"+NAME+r"\s+(.+)$", body, re.I)
    if not single:
        return []
    rest = single.group(1)
    events = event_links(node)
    result = []
    def add(category, title, key=None):
        r = entry(category, date, title, source, key)
        if r:
            result.append(r)
    # Joint subject is allowed only for a shared presentation, not an individual award.
    joint = re.match(r"^and [A-Z][A-Za-z .-]{2,70} (presented\b.+)$", rest)
    presentation = joint.group(1) if joint else rest
    if re.match(r"^(?:(?:visited .{1,80} to )?presented\b|attended\b|participated in\b|showcased\b)", presentation, re.I) and events:
        prefix = "Research presentation" if re.search(r"\bpresented\b", presentation, re.I) else "Conference participation"
        for event in events:
            add("Conference", prefix+" — "+event, "conference|"+date[:4]+"|"+event_key(event))
        if not joint and re.search(r"\band received (?:the )?best poster award\b", rest, re.I):
            add("Award", "Best Poster Award — "+events[0], "award|"+date[:4]+"|bestposter|"+event_key(events[0]))
    award = re.match(r"^(?:has )?(?:received|won|was awarded|is awarded|earned) (?:the |an? )?(.+)$", rest, re.I)
    if award and re.search(r"\b(?:award|grant|fellowship|scholarship|medal|recognition|travel support)\b", award.group(1), re.I):
        title = re.split(r"\b(?:to attend|at the|for attending|held at)\b", award.group(1), maxsplit=1, flags=re.I)[0]
        title = re.split(r"\bat \b", title, maxsplit=1, flags=re.I)[0]
        if "travel and accommodation" in title.lower():
            title = "Travel and accommodation support"
        if safe_title(title):
            add("Award", clean(title)+( " — "+events[0] if events and event_key(events[0]) not in event_key(title) else ""))
    talk = re.match(r"^(?:delivered|gave) (?:an? |the )?(invited talk|keynote|seminar|lecture|tutorial|talk)\b", rest, re.I)
    if talk and events:
        add("Talk", talk.group(1).capitalize()+" — "+events[0])
    if re.match(r"^(?:has )?successfully defended (?:his|their|the) Ph\.?D\.? thesis\b", rest, re.I):
        add("Achievement", "Successfully defended PhD thesis", "defence|"+date[:4])
    if re.match(r"^(?:has )?successfully passed (?:his|the) Ph\.?D\.? comprehensive examination\b", rest, re.I):
        add("Achievement", "Passed PhD comprehensive examination", "comprehensive|"+date[:4])
    return result

def advisor_records(root):
    headers = [h for h in root.all("header", "major") if any(x.text()=="News" for x in h.all("h3"))]
    if len(headers) != 1:
        raise ValueError("Expected faculty news section missing")
    result = []
    for li in headers[0].all("li"):
        m = re.match(r"^(20\d{2})-([A-Za-z]{3})\.?\s*(\d{1,2}):\s*(.+)$", li.text())
        if m and m.group(2).title() in MONTHS:
            date = f"{m.group(1)}-{MONTHS[m.group(2).title()]:02d}-{int(m.group(3)):02d}"
            if safe_date(date):
                result.extend(news_record(date, m.group(4), li, ADVISOR))
    return result

def lab_records(root):
    cards = list(root.all("li", "announcement-item"))
    if not cards:
        raise ValueError("Expected lab announcements missing")
    result = []
    for li in cards:
        time, p = li.first("time"), li.first("p")
        if time and p and safe_date(time.attrs.get("datetime")):
            result.extend(news_record(time.attrs["datetime"], p.text(), p, LAB))
    return result

def award_records(root):
    years = list(root.all("section", "aw-year"))
    if not years:
        raise ValueError("Expected award year sections missing")
    result = []
    for section in years:
        year = section.first("h2")
        if not year or not safe_date(year.text()):
            continue
        for card in section.all("li", "aw-card"):
            who, title = card.first("p", "aw-who"), card.first("h3")
            if who and title and re.fullmatch(NAME, who.text(), re.I):
                r = entry("Award", year.text(), title.text(), AWARDS)
                if r:
                    result.append(r)
    return result

def approved_history():
    # Previously checked public facts. Official institutional links where possible;
    # earlier self-reported talks are explicitly labelled as the approved profile.
    rows = [
      ("Conference", "2026-09", "Research presentation — IEEE PIMRC 2026", LAB, "conference|2026|pimrc"),
      ("Conference", "2026-07-17", "Research presentation — IEEE SPCOM 2026", LAB, "conference|2026|spcom"),
      ("Talk", "2026-04", "Second doctoral open seminar · IIT Mandi", PROFILE+"#news", None),
      ("Conference", "2025-10", "Research poster — India Mobile Congress 2025", PROFILE+"#news", "conference|2025|imc"),
      ("Conference", "2025-06-05", "Research presentation — IEEE EuCNC/6G Summit", ADVISOR, "conference|2025|eucnc"),
      ("Achievement", "2025-05", "Sanchar Mitra Certificate of Recognition · Department of Telecommunications", LINKEDIN, None),
      ("Talk", "2025-02", "First doctoral open seminar · IIT Mandi", PROFILE+"#news", None),
      ("Award", "2024-12-17", "Best Poster Award — IEEE ANTS 2024", ADVISOR, "award|2024|bestposter|ants"),
      ("Conference", "2024-12-17", "Research presentation — IEEE ANTS 2024", ADVISOR, "conference|2024|ants"),
      ("Award", "2024-12-10", "IEEE CommSoc Travel Grant — IEEE ANTS-24", ADVISOR, None),
      ("Conference", "2024-10-17", "Conference participation — India Mobile Congress 2024", ADVISOR, "conference|2024|imc"),
      ("Conference", "2024-10-17", "Conference participation — World Telecommunication Standardization Assembly (WTSA-24)", ADVISOR, "conference|2024|wtsa"),
      ("Award", "2024-09-30", "Travel and accommodation support — World Telecommunication Standardization Assembly (WTSA-24)", ADVISOR, None),
    ]
    return [r for r in (entry(*row) for row in rows) if r]

def self_test():
    html = '<p>Anuranjan Jha and Shreya Srivastava presented the lab’s work at <a href="https://pimrc2026.ieee-pimrc.org/">IEEE PIMRC 2026</a>.</p>'
    p = tree(html).first("p")
    assert news_record("2026-09", p.text(), p, LAB)[0]["category"] == "Conference"
    assert not news_record("2026-09", "Other Person received a Best Paper Award with Anuranjan Jha", p, LAB)
    assert not news_record("2026-09", "Anuranjan Jha and Other Person won an award", p, LAB)
    assert not news_record("2026-09", "Anuranjan Jha submitted a paper", p, LAB)
    assert news_record("2026-09", "Congratulations to Anuranjan Jha, PhD scholar under Dr. Adarsh Patel, on successfully defending his PhD thesis!", p, LAB)[0]["category"] == "Achievement"
    assert not safe_date("2099-01-01")
    assert not safe_title("Confidential award nomination")
    print("News identity, shared-subject, public date and publication-status tests passed.")

def main():
    self_test()
    cache = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    items = {r["id"]: r for r in approved_history()}
    for r in cache.get("items", []):
        if r.get("category") != "Publication" and r.get("source_url") in SOURCES and safe_date(r.get("date")) and safe_title(r.get("title")) and re.fullmatch(r"[0-9a-f]{20}", str(r.get("id", ""))) and r.get("category") in CATEGORIES:
            items[r["id"]] = r
    status = {}
    for url, fn in ((ADVISOR, advisor_records), (LAB, lab_records), (AWARDS, award_records)):
        try:
            records = fn(fetch(url))
            for r in records:
                if r:
                    old = items.get(r["id"])
                    # Choose the more precise date; prefer the lab for equal dates.
                    if not old or len(r["date"]) >= len(old["date"]):
                        items[r["id"]] = r
            status[SOURCES[url]] = "checked"
            print(f"{SOURCES[url]}: {len(records)} matching public records")
        except Exception as exc:
            status[SOURCES[url]] = "unavailable; retained previously verified entries"
            print(f"::warning::{SOURCES[url]} unavailable ({type(exc).__name__}); retaining news history")
    feed = json.loads(Path("publications.json").read_text(encoding="utf-8"))
    for r in records_from(feed):
        item = entry("Publication", r.get("published_date", str(r["year"])), r["title"], doi_url(r["doi"]), "doi|"+r["doi"])
        if item:
            items[item["id"]] = item
    result = {"identity": IDENTITY, "orcid": ORCID, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(), "sources": status, "items": sorted(items.values(), key=lambda r:(r["date"], r["category"] == "Award", r["title"].casefold()), reverse=True)}
    # Extend the existing daily public snapshot; publication and news rules remain unchanged.
    result["training_credentials"] = sync_training(cache.get("training_credentials", []))
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"Research news: {len(items)} source-linked items; no unverified or private inputs.")

if __name__ == "__main__":
    main()
