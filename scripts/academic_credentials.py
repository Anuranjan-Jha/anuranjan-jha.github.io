"""Public technical credentials: curated records + issuer-asserted ORCID qualifications.

Edit academic-credentials.json to maintain the reviewed training list. The daily
research-news job reads public ORCID qualifications; it never scrapes LinkedIn,
writes to ORCID, downloads private certificates or exposes credential identifiers.
"""
import datetime as dt
import json
import re
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ORCID = "0009-0007-7657-2389"
ORCID_PROFILE = f"https://orcid.org/{ORCID}"
QUALIFICATIONS = f"https://pub.orcid.org/v3.0/{ORCID}/qualifications"
CURATED_FILE = Path("academic-credentials.json")
BEGIN = "<!-- BEGIN TECHNICAL TRAINING -->"
END = "<!-- END TECHNICAL TRAINING -->"
RELEVANT = re.compile(r"\b(?:training|workshop|summer school|winter school|course|certificat\w*|credential|professional development|onramp)\b", re.I)
EXCLUDE = re.compile(r"\b(?:conference|symposium|poster|paper|presentation|presenter|reviewer|peer review|reviewing|award|medal|rank|degree|honou?r|volunteer|seminar|webinar|nomination|pending|submitted|unpublished|confidential|private)\b", re.I)


def normalize(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return " ".join(re.findall(r"\w+", text))


def clean_text(value, limit=180):
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split())
    if not 3 <= len(value) <= limit or re.search(r"[<>@]|https?://|\b\d{9,}\b", value, re.I):
        return ""
    return value


def issuer_key(name):
    key = normalize(name)
    aliases = {
        "indian institute of technology mandi": "iit mandi",
        "indian institute of technology iit mandi": "iit mandi",
        "indian institute of science bengaluru": "iisc bengaluru",
        "indian institute of science bangalore": "iisc bengaluru",
        "indian institute of science": "iisc bengaluru",
        "iisc": "iisc bengaluru",
        "ieee information theory society": "ieee itsoc",
    }
    return aliases.get(key, key)


def title_key(title):
    key = normalize(title)
    if re.search(r"\b5g\b", key) and "beyond" in key and re.search(r"\btechnolog(?:y|ies)\b", key):
        return "technologies 5g beyond"
    if ("jtg" in key or "information theory society" in key or "itsoc" in key) and "summer school" in key:
        return "jtg ieee itsoc summer school"
    # Remove common certificate wrappers and dates without removing the technical topic.
    key = re.sub(r"\b(?:certificate|certification|participation|attendance|completion|of|in|on|for|at|the|20\d{2})\b", " ", key)
    return " ".join(key.split())


def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", value):
        return ""
    try:
        parts = list(map(int, value.split("-")))
        date = dt.date(*(parts + [1] * (3 - len(parts))))
        return value if dt.date(2000, 1, 1) <= date <= dt.date.today() else ""
    except ValueError:
        return ""


def orcid_date(value):
    if not isinstance(value, dict):
        return ""
    parts = []
    for field in ("year", "month", "day"):
        item = value.get(field)
        v = item.get("value") if isinstance(item, dict) else None
        if not v:
            break
        if not str(v).isdigit():
            return ""
        parts.append(str(v).zfill(4 if field == "year" else 2))
    return valid_date("-".join(parts))


def safe_url(value):
    if not isinstance(value, str) or len(value) > 500 or re.search(r"\s|[<>]", value):
        return ""
    try:
        p = urlsplit(value)
        return value if p.scheme == "https" and p.hostname and not p.username and not p.password and not p.query else ""
    except ValueError:
        return ""


def curated_records():
    data = json.loads(CURATED_FILE.read_text(encoding="utf-8"))
    if data.get("identity") != "Anuranjan Jha" or data.get("orcid") != ORCID:
        raise ValueError("Unexpected curated credentials identity")
    records = data.get("curated_training")
    if not isinstance(records, list):
        raise ValueError("Invalid curated training list")
    out = []
    for record in records:
        if not isinstance(record, dict) or not all((
            clean_text(record.get("title")), clean_text(record.get("issuer")),
            valid_date(record.get("date")), clean_text(record.get("description")),
            safe_url(record.get("source_url")), safe_url(record.get("profile_url")),
            clean_text(record.get("source_label"), 80),
        )):
            raise ValueError("Invalid curated training record")
        out.append(record)
    return out


def deduplicate(curated, automatic):
    """Keep reviewed records first; collapse variants of the same issuer/course/year."""
    retained = {}
    for r in [*curated, *automatic]:
        if not isinstance(r, dict):
            continue
        title, issuer, date = clean_text(r.get("title")), clean_text(r.get("issuer")), valid_date(r.get("date"))
        if not title or not issuer or not date:
            continue
        key = (issuer_key(issuer), title_key(title), date[:4])
        if key[1]:
            retained.setdefault(key, r)
    return sorted(retained.values(), key=lambda r: (r["date"], r["title"].casefold()), reverse=True)


def parse_qualifications(data):
    """Accept only public qualifications asserted by the named issuing organisation."""
    if not isinstance(data, dict) or data.get("path") != f"/{ORCID}/qualifications" or not isinstance(data.get("affiliation-group"), list):
        raise ValueError("Unexpected public qualifications response")
    records = []
    for group in data["affiliation-group"]:
        if not isinstance(group, dict) or not isinstance(group.get("summaries"), list):
            raise ValueError("Unexpected qualification group")
        for wrapped in group["summaries"]:
            if not isinstance(wrapped, dict):
                raise ValueError("Unexpected qualification summary")
            q = wrapped.get("qualification-summary")
            if not isinstance(q, dict):
                raise ValueError("Unexpected qualification summary")
            if str(q.get("visibility", "")).upper() != "PUBLIC":
                continue
            org = q.get("organization") or {}
            source = q.get("source") or {}
            issuer = clean_text(org.get("name"))
            source_name = (source.get("source-name") or {}).get("value")
            client_id = (source.get("source-client-id") or {}).get("path", "")
            org_id = (org.get("disambiguated-organization") or {}).get("disambiguated-organization-identifier")
            # Do not mistake a self-entered record or generic import application for issuer verification.
            if not issuer or not isinstance(client_id, str) or not client_id.startswith("APP-") or not org_id:
                continue
            if issuer_key(issuer) != issuer_key(source_name):
                continue
            title = clean_text(q.get("role-title"))
            date = orcid_date(q.get("start-date")) or orcid_date(q.get("end-date"))
            if not title or not date or not RELEVANT.search(title) or EXCLUDE.search(title):
                continue
            # Store only display fields, not put codes, certificate IDs, or other private attributes.
            records.append({"title": title, "issuer": issuer, "date": date,
                            "source_url": ORCID_PROFILE, "source_label": "Issuer-asserted ORCID record"})
    return deduplicate([], records)


def read_public_qualifications():
    req = Request(QUALIFICATIONS, headers={"Accept": "application/json", "User-Agent": "AnuranjanJhaAcademicWebsite/1.0"})
    with urlopen(req, timeout=15) as response:
        if response.geturl().rstrip("/") != QUALIFICATIONS or "json" not in response.headers.get("Content-Type", "").lower():
            raise ValueError("Unexpected ORCID response")
        content = response.read(2_000_001)
        if len(content) > 2_000_000:
            raise ValueError("Unexpected ORCID response size")
        return json.loads(content)


def valid_automatic(records):
    """Restrict a cached row to public display fields generated by this module."""
    if not isinstance(records, list):
        return []
    out = []
    for r in records:
        if not isinstance(r, dict):
            continue
        title, issuer, date = clean_text(r.get("title")), clean_text(r.get("issuer")), valid_date(r.get("date"))
        if title and issuer and date and r.get("source_url") == ORCID_PROFILE and r.get("source_label") == "Issuer-asserted ORCID record" and RELEVANT.search(title) and not EXCLUDE.search(title):
            out.append({"title": title, "issuer": issuer, "date": date,
                        "source_url": ORCID_PROFILE, "source_label": "Issuer-asserted ORCID record"})
    return out


def sync_training(previous):
    """On a successful read, replace the public snapshot; on failure, retain last verified rows."""
    try:
        records = parse_qualifications(read_public_qualifications())
        print(f"Public issuer-asserted technical qualifications: {len(records)}")
        return records
    except Exception as exc:
        print(f"::warning::Public qualifications unavailable ({type(exc).__name__}); retaining previously verified training records")
        return valid_automatic(previous)


def date_label(date):
    p = date.split("-")
    if len(p) == 1:
        return date
    return dt.date(int(p[0]), int(p[1]), int(p[2]) if len(p) == 3 else 1).strftime("%b %Y")


def render_training(html, automatic):
    """Render server-side for readers and crawlers, using the existing timeline style."""
    if html.count(BEGIN) != 1 or html.count(END) != 1:
        raise ValueError("Unexpected technical training section markers")
    entries = deduplicate(curated_records(), valid_automatic(automatic))
    def anchor(url, label):
        return '<a href="' + escape(url, quote=True) + '">' + escape(label) + '</a>'
    cards = []
    for r in entries:
        details = escape(r["issuer"])
        if r.get("description"):
            details += " · " + escape(r["description"])
        details += " " + anchor(r["source_url"], r["source_label"])
        if r.get("profile_url"):
            details += " · " + anchor(r["profile_url"], "Profile record")
        cards.append('<li><time datetime="' + escape(r["date"], quote=True) + '">' +
                     escape(date_label(r["date"])) + '</time><div><strong>' + escape(r["title"]) +
                     '</strong><p>' + details + '</p></div></li>')
    body = '\n        <ol class="timeline">' + ''.join(cards) + '</ol>\n        '
    before, after = html.split(BEGIN, 1)
    _, tail = after.split(END, 1)
    return before + BEGIN + body + END + tail


def render_undergraduate_distinction(html):
    """Clarify the confirmed rank only on the deployed website, without altering CV inputs."""
    data = json.loads(CURATED_FILE.read_text(encoding="utf-8"))
    if data.get("identity") != "Anuranjan Jha" or data.get("orcid") != ORCID:
        raise ValueError("Unexpected curated credentials identity")
    distinction = data.get("undergraduate_distinction", {})
    detail = clean_text(distinction.get("detail"))
    summary = clean_text(distinction.get("education_summary"))
    source = safe_url(distinction.get("source_url"))
    if not detail or not summary or not source:
        raise ValueError("Invalid undergraduate rank clarification")
    education = '<p>Gold Medal · Academic distinction</p>'
    award = '<h3>B.E. Gold Medal</h3><p>Electronics and Communication Engineering, Manipur Institute of Technology, Manipur University.</p>'
    if html.count(education) != 1 or html.count(award) != 1:
        raise ValueError("Unexpected degree distinction markup")
    html = html.replace(education, '<p>' + escape(summary) + '</p>', 1)
    return html.replace(award, award + '<p>' + escape(detail) + ' <a href="' +
                        escape(source, quote=True) + '">Rank certificate listing</a></p>', 1)
