#!/usr/bin/env python3
"""Synchronize public journal and conference publications by verified ORCID/DOI."""
import datetime as dt
import html
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

ORCID = "0009-0007-7657-2389"
CROSSREF = "https://api.crossref.org/works"
ORCID_WORKS = f"https://pub.orcid.org/v3.0/{ORCID}/works"
OUT = Path("publications.json")
TYPES = {"journal-article", "proceedings-article"}


def doi_key(value):
    """Canonical DOI identity; resolver links and bare DOI strings are aliases."""
    value = str(value or "").strip()
    if value.lower().startswith("doi:"):
        value = value[4:].strip()
    if value.lower().startswith(("https://", "http://")):
        try:
            resolver = urlsplit(value)
        except ValueError:
            return ""
        if resolver.netloc.lower() not in {"doi.org", "dx.doi.org"}:
            return ""
        value = unquote(resolver.path.lstrip("/"))
    value = value.lower()
    return value if re.fullmatch(r"10\.\d{4,9}/\S+", value) else ""


def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", str(value or ""))).split())


def get_json(url, orcid=False):
    headers = {"Accept": "application/json", "User-Agent": "AnuranjanJhaAcademicWebsite/1.0 (https://anuranjan-jha.github.io/)"}
    # The public API is intentionally anonymous: never request limited/private works.
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=25) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code not in {429, 500, 502, 503, 504}):
                raise
            time.sleep(2 ** (attempt + 1))


def author_orcid(author):
    return str(author.get("ORCID", "")).rstrip("/").split("/")[-1].upper()


def name_match(author):
    return clean(author.get("given")).casefold() == "anuranjan" and clean(author.get("family")).casefold() == "jha"


def normalize(work, on_orcid=False):
    doi = doi_key(work.get("DOI"))
    kind = work.get("type")
    if not doi or kind not in TYPES:
        return None
    authors = work.get("author") or []
    # ORCID filter can also match non-author contributors. Require author identity.
    if not any(author_orcid(a) == ORCID for a in authors):
        # Public ORCID DOI + publisher name is sufficient only if the matching
        # author has no contradictory ORCID in the publisher metadata.
        if not on_orcid or not any(name_match(a) and not author_orcid(a) for a in authors):
            return None
    titles = work.get("title") or []
    title = clean(titles[0] if titles else "")
    venues = work.get("container-title") or []
    venue = clean(venues[0] if venues else "")
    year, published_date = None, None
    today = dt.date.today()
    for field in ("published", "published-print", "published-online", "issued"):
        parts = (work.get(field) or {}).get("date-parts") or []
        if not parts or not isinstance(parts[0], list) or not 1 <= len(parts[0]) <= 3:
            continue
        p = parts[0]
        if not all(type(n) is int for n in p):
            continue
        try:
            earliest = dt.date(* (p + [1] * (3 - len(p))))
        except ValueError:
            continue
        if earliest > today or earliest.year < 1900:
            continue
        year = earliest.year
        published_date = earliest.isoformat()[:{1: 4, 2: 7, 3: 10}[len(p)]]
        break
    if not title or not venue or not year:
        return None
    names = [clean(a.get("name") or (str(a.get("given", "")) + " " + str(a.get("family", "")))) for a in authors]
    if not all(names):
        return None
    return {"doi": doi, "title": title, "year": year, "published_date": published_date, "type": kind, "venue": venue,
            "authors": names, "verified_by": "ORCID + Crossref" if on_orcid else "Crossref ORCID"}


def crossref_records():
    cursor = "*"
    while True:
        params = {"filter": "orcid:" + ORCID, "rows": 100, "cursor": cursor}
        data = get_json(CROSSREF + "?" + urlencode(params))["message"]
        items = data["items"]
        yield from items
        next_cursor = data.get("next-cursor")
        if len(items) < 100 or not next_cursor or next_cursor == cursor:
            return
        cursor = next_cursor
        time.sleep(0.2)


def orcid_dois():
    data = get_json(ORCID_WORKS, orcid=True)
    if "group" not in data:
        raise ValueError("Unexpected ORCID response")
    result = set()
    for group in data["group"]:
        for work in group.get("work-summary", []):
            if work.get("visibility", "").upper() != "PUBLIC":
                continue
            for item in (work.get("external-ids") or {}).get("external-id", []):
                if item.get("external-id-type", "").lower() == "doi" and item.get("external-id-relationship") == "self":
                    doi = doi_key(item.get("external-id-value"))
                    if doi:
                        result.add(doi)
    return result


def count_public_peer_review_credits(data):
    """Aggregate public, organization-asserted ORCID review groups only."""
    if data.get("path") != f"/{ORCID}/peer-reviews" or not isinstance(data.get("group"), list):
        raise ValueError("Unexpected ORCID peer review response")
    total = 0
    for group in data["group"]:
        subgroups = group.get("peer-review-group")
        if not isinstance(subgroups, list):
            raise ValueError("Unexpected ORCID review group")
        for subgroup in subgroups:
            summaries = subgroup.get("peer-review-summary")
            if not isinstance(summaries, list):
                raise ValueError("Unexpected ORCID review summary")
            if any(str(s.get("visibility", "")).upper() == "PUBLIC"
                   and str(((s.get("source") or {}).get("source-client-id") or {}).get("path", "")).startswith("APP-")
                   and str(s.get("reviewer-role") or "reviewer").lower() == "reviewer"
                   and str(s.get("review-type") or "review").lower() == "review"
                   for s in summaries):
                total += 1  # one credit per ORCID-deduplicated review subgroup
    return total


def sync_public_peer_reviews():
    # Never use credentials, private records, full review endpoints, or store review metadata.
    try:
        data = get_json(f"https://pub.orcid.org/v3.0/{ORCID}/peer-reviews", orcid=True)
        count = count_public_peer_review_credits(data)
        print(f"ORCID public organizational peer review credits: {count}.")
        return {"count": count, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    except Exception as exc:
        print(f"::warning::ORCID public peer review count unavailable ({type(exc).__name__})")
        return {"count": None, "checked_at": None}


def main():
    cached = json.loads(OUT.read_text()) if OUT.exists() else {"records": []}
    # Retain prior verified records across temporary failures or incomplete indexes.
    if cached.get("orcid", ORCID) != ORCID:
        raise ValueError("Cached identity mismatch")
    records = {r["doi"]: r for r in cached.get("records", [])
               if doi_key(r.get("doi")) == r.get("doi") and r.get("type") in TYPES
               and r.get("verified_by") in {"ORCID + Crossref", "Crossref ORCID"}
               and type(r.get("year")) is int and 1900 <= r["year"] <= dt.date.today().year
               and clean(r.get("title")) and clean(r.get("venue"))
               and isinstance(r.get("authors"), list) and r["authors"]
               and all(isinstance(a, str) and clean(a) for a in r["authors"])}
    sources = {"Crossref": "unavailable", "ORCID": "unavailable"}
    direct = {}
    try:
        for work in crossref_records():
            doi = doi_key(work.get("DOI"))
            if doi:
                direct[doi] = work
            entry = normalize(work)
            if entry:
                records[entry["doi"]] = entry
        sources["Crossref"] = "ok"
    except Exception as exc:
        print(f"::warning::Crossref ORCID search incomplete ({type(exc).__name__})")
    try:
        identifiers = orcid_dois()
        sources["ORCID"] = "ok"
        for doi in sorted(identifiers):
            try:
                work = direct.get(doi) or get_json(CROSSREF + "/" + quote(doi, safe=""))["message"]
                if doi_key(work.get("DOI")) != doi:
                    raise ValueError("Publisher DOI does not match public ORCID record")
                entry = normalize(work, on_orcid=True)
                if entry:
                    records[entry["doi"]] = entry
            except HTTPError as exc:
                if exc.code != 404:
                    print(f"::warning::Metadata lookup incomplete for {doi}: HTTP {exc.code}")
                    sources["Crossref"] = "partial"
            except Exception as exc:
                print(f"::warning::Metadata lookup incomplete for {doi}: {type(exc).__name__}")
                sources["Crossref"] = "partial"
            time.sleep(0.2)
    except Exception as exc:
        print(f"::warning::ORCID works unavailable ({type(exc).__name__}); preserving cached entries")
    result = {"orcid": ORCID, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "sources": sources, "peer_reviews": sync_public_peer_reviews(), "records": sorted(records.values(), key=lambda r: (-r["year"], r["title"].casefold(), r["doi"]))}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Sources: {sources}. {len(records)} verified DOI records.")


def self_test():
    base = {"DOI": "10.1234/TEST", "type": "journal-article", "title": ["Example title"],
            "container-title": ["Example journal"], "published": {"date-parts": [[2026]]},
            "author": [{"given": "Anuranjan", "family": "Jha", "ORCID": "https://orcid.org/" + ORCID}]}
    assert normalize(base)["doi"] == "10.1234/test"
    # Duplicate ORCID/Crossref records must resolve to a single DOI key.
    aliases = ["10.1234/TEST", "doi:10.1234/test",
               "https://doi.org/10.1234%2FTEST", "http://dx.doi.org/10.1234/test"]
    duplicate_records = [normalize(dict(base, DOI=alias)) for alias in aliases]
    assert all(entry is not None for entry in duplicate_records)
    assert len({entry["doi"] for entry in duplicate_records}) == 1
    assert doi_key("https://example.invalid/10.1234/test") == ""
    distinct = normalize(dict(base, DOI="10.1234/other", type="proceedings-article"))
    assert distinct and distinct["doi"] != duplicate_records[0]["doi"]
    name_only = dict(base, author=[{"given": "Anuranjan", "family": "Jha"}])
    assert normalize(name_only) is None
    assert normalize(name_only, on_orcid=True) is not None
    assert normalize(dict(base, type="posted-content")) is None
    assert normalize(dict(base, author=[{"given": "Other", "family": "Jha"}]), on_orcid=True) is None
    wrong_id = dict(base, author=[{"given": "Anuranjan", "family": "Jha", "ORCID": "https://orcid.org/0000-0001-2345-6789"}])
    assert normalize(wrong_id, on_orcid=True) is None
    assert normalize(dict(base, **{"container-title": []})) is None
    future = dict(base, published={"date-parts": [[dt.date.today().year + 1]]})
    assert normalize(future) is None
    public_review = {"visibility": "PUBLIC", "source": {"source-client-id": {"path": "APP-TEST"}}}
    private_review = dict(public_review, visibility="PRIVATE")
    self_review = dict(public_review, source={"source-orcid": {"path": ORCID}})
    peer_data = {"path": f"/{ORCID}/peer-reviews", "group": [{"peer-review-group": [
        {"peer-review-summary": [public_review, public_review]},
        {"peer-review-summary": [private_review]},
        {"peer-review-summary": [self_review]},
        {"peer-review-summary": [dict(public_review, **{"reviewer-role": "editor"})]},
    ]}]}
    assert count_public_peer_review_credits(peer_data) == 1
    assert count_public_peer_review_credits({"path": f"/{ORCID}/peer-reviews", "group": []}) == 0
    print("Public identity, DOI, publication type, venue and date checks passed.")


if __name__ == "__main__":
    self_test()
    main()
