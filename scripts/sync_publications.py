#!/usr/bin/env python3
"""Synchronize public journal and conference publications by verified ORCID/DOI."""
import datetime as dt
import html
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ORCID = "0009-0007-7657-2389"
CROSSREF = "https://api.crossref.org/works"
ORCID_WORKS = f"https://pub.orcid.org/v3.0/{ORCID}/works"
OUT = Path("publications.json")
TYPES = {"journal-article", "proceedings-article"}


def doi_key(value):
    value = str(value or "").strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if value.startswith(prefix):
            value = value[len(prefix):].strip()
    return value if re.fullmatch(r"10\.\d{4,9}/\S+", value) else ""


def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", str(value or ""))).split())


def get_json(url, orcid=False):
    headers = {"Accept": "application/json", "User-Agent": "AnuranjanJhaAcademicWebsite/1.0 (https://anuranjan-jha.github.io/)"}
    if orcid and os.environ.get("ORCID_READ_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["ORCID_READ_TOKEN"]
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
        if not on_orcid or not any(name_match(a) for a in authors):
            return None
    titles = work.get("title") or []
    title = clean(titles[0] if titles else "")
    venues = work.get("container-title") or []
    venue = clean(venues[0] if venues else "")
    year = None
    for field in ("published", "published-print", "published-online", "issued"):
        parts = (work.get(field) or {}).get("date-parts") or []
        if parts and parts[0] and isinstance(parts[0][0], int):
            year = parts[0][0]
            break
    if not title or not year or not 1900 <= year <= dt.date.today().year + 1:
        return None
    names = [clean(a.get("name") or (str(a.get("given", "")) + " " + str(a.get("family", "")))) for a in authors]
    return {"doi": doi, "title": title, "year": year, "type": kind, "venue": venue,
            "authors": [n for n in names if n], "verified_by": "ORCID + Crossref" if on_orcid else "Crossref ORCID"}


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
            for item in (work.get("external-ids") or {}).get("external-id", []):
                if item.get("external-id-type", "").lower() == "doi" and item.get("external-id-relationship") == "self":
                    doi = doi_key(item.get("external-id-value"))
                    if doi:
                        result.add(doi)
    return result


def main():
    cached = json.loads(OUT.read_text()) if OUT.exists() else {"records": []}
    # Retain prior verified records across temporary failures or incomplete indexes.
    records = {r["doi"]: r for r in cached.get("records", [])}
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
              "sources": sources, "records": sorted(records.values(), key=lambda r: (-r["year"], r["title"].casefold(), r["doi"]))}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Sources: {sources}. {len(records)} verified DOI records.")


def self_test():
    base = {"DOI": "10.1234/TEST", "type": "journal-article", "title": ["Example title"],
            "container-title": ["Example journal"], "published": {"date-parts": [[2026]]},
            "author": [{"given": "Anuranjan", "family": "Jha", "ORCID": "https://orcid.org/" + ORCID}]}
    assert normalize(base)["doi"] == "10.1234/test"
    name_only = dict(base, author=[{"given": "Anuranjan", "family": "Jha"}])
    assert normalize(name_only) is None
    assert normalize(name_only, on_orcid=True) is not None
    assert normalize(dict(base, type="posted-content")) is None
    assert normalize(dict(base, author=[{"given": "Other", "family": "Jha"}]), on_orcid=True) is None
    print("Identity, DOI and publication-type checks passed.")


if __name__ == "__main__":
    self_test()
    main()
