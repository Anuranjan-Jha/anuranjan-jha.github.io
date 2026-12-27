#!/usr/bin/env python3
"""Build a public academic CV, bibliography and statistics from verified DOI metadata.
No write operations are made to ORCID, Crossref, Zenodo or any DOI registry.
"""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import quote
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, HRFlowable

ORCID = "0009-0007-7657-2389"
SITE = "https://anuranjan-jha.github.io/"
KNOWN = {"10.1109/pimrc69400.2026.11711672", "10.1109/spcom71105.2026.11622949",
         "10.1109/eucnc/6gsummit63408.2025.11036936", "10.1109/ants63515.2024.10898371"}
TYPES = {"journal-article", "proceedings-article"}


def clean(s):
    return " ".join(html.unescape(str(s or "")).split())


def records_from(feed):
    if feed.get("orcid") != ORCID or not isinstance(feed.get("records"), list):
        raise ValueError("Unexpected publication feed identity or schema")
    records = {}
    for r in feed["records"]:
        doi = str(r.get("doi", "")).strip().lower()
        if not re.fullmatch(r"10\.\d{4,9}/\S+", doi) or r.get("type") not in TYPES:
            continue
        if r.get("verified_by") not in {"ORCID + Crossref", "Crossref ORCID"}:
            continue
        year = r.get("year")
        if type(year) is not int or not 1900 <= year <= dt.date.today().year + 1:
            continue
        authors = r.get("authors")
        if not isinstance(authors, list) or not authors or not all(isinstance(a, str) and clean(a) for a in authors):
            continue
        title, venue = clean(r.get("title")), clean(r.get("venue"))
        if title:
            records[doi] = {"doi": doi, "year": year, "title": title, "venue": venue,
                            "type": r["type"], "authors": [clean(a) for a in authors]}
    # Do not deploy an unexpectedly incomplete CV or bibliography.
    if not KNOWN.issubset(records):
        raise ValueError("Verified baseline publications missing; preserving previous deployment")
    return sorted(records.values(), key=lambda r: (-r["year"], r["title"].casefold(), r["doi"]))


def doi_url(doi):
    return "https://doi.org/" + quote(doi, safe="/")


def tex(value):
    replacements = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
                    "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(replacements.get(c, c) for c in value)


def bibtex(records):
    entries = []
    for r in records:
        suffix = hashlib.sha256(r["doi"].encode()).hexdigest()[:10]
        key = "jha" + str(r["year"]) + "_" + suffix
        kind, field = ("article", "journal") if r["type"] == "journal-article" else ("inproceedings", "booktitle")
        fields = [("author", " and ".join(tex(a) for a in r["authors"])),
                  ("title", "{" + tex(r["title"]) + "}"), ("year", str(r["year"]))]
        if r["venue"]:
            fields.append((field, tex(r["venue"])))
        fields.extend([("doi", tex(r["doi"])), ("url", tex(doi_url(r["doi"])))])
        entries.append("@" + kind + "{" + key + ",\n" + ",\n".join("  " + k + " = {" + v + "}" for k, v in fields) + "\n}")
    return "% Generated from verified public ORCID and Crossref metadata. UTF-8.\n% Journal and conference papers only; no draft or reserved DOI.\n\n" + "\n\n".join(entries) + "\n"


def pdf_cv(path, records, month):
    # Public academic details curated from the existing IIT Mandi academic homepage.
    fonts = Path("/usr/share/fonts/truetype/dejavu")
    if all((fonts / name).exists() for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")):
        pdfmetrics.registerFont(TTFont("CV-Regular", str(fonts / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("CV-Bold", str(fonts / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("CV-Regular", normal="CV-Regular", bold="CV-Bold", italic="CV-Regular", boldItalic="CV-Bold")
        regular, bold = "CV-Regular", "CV-Bold"
    else:
        regular, bold = "Helvetica", "Helvetica-Bold"
    navy, teal, muted = colors.HexColor("#102C3D"), colors.HexColor("#087A78"), colors.HexColor("#526773")
    title = ParagraphStyle("Name", fontName=bold, fontSize=23, leading=27, textColor=navy, spaceAfter=4)
    sub = ParagraphStyle("Sub", fontName=regular, fontSize=10.4, leading=14, textColor=navy, spaceAfter=5)
    head = ParagraphStyle("Section", fontName=bold, fontSize=12, leading=15, textColor=teal, spaceBefore=11, spaceAfter=5, keepWithNext=True)
    body = ParagraphStyle("Body", fontName=regular, fontSize=9.5, leading=13, textColor=navy, spaceAfter=5, alignment=TA_LEFT)
    small = ParagraphStyle("Small", fontName=regular, fontSize=8.4, leading=11.7, textColor=muted, spaceAfter=5)
    pub = ParagraphStyle("Publication", parent=body, spaceAfter=7)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=43, rightMargin=43, topMargin=41, bottomMargin=43,
                            title="Anuranjan Jha - Academic CV", author="Anuranjan Jha", subject="Academic curriculum vitae", invariant=1)
    story = [Paragraph("Anuranjan Jha", title), Paragraph("Academic CV | Ph.D. Research Scholar, IIT Mandi", sub),
             Paragraph("Wireless Communications &amp; Statistical Signal Processing", sub),
             Paragraph('InfoComm Lab, School of Computing and Electrical Engineering, Indian Institute of Technology Mandi, India', small),
             Paragraph(f'<link href="{SITE}" color="#087A78">Academic website</link> &nbsp; | &nbsp; <link href="https://orcid.org/{ORCID}" color="#087A78">ORCID {ORCID}</link> &nbsp; | &nbsp; <link href="https://github.com/Anuranjan-Jha" color="#087A78">GitHub</link>', small),
             HRFlowable(width="100%", thickness=.8, color=teal, spaceAfter=5)]
    def section(name):
        story.append(Paragraph(name, head))
    def line(text, style=body):
        story.append(Paragraph(text, style))
    section("Research profile")
    line("Doctoral research in statistical signal detection, mathematical modelling, performance analysis and optimization for energy-efficient wireless communication. Research interests include ambient backscatter communication, correlated RF source signals, multi-antenna systems, RIS/IRS and wireless networks.")
    section("Education")
    line("<b>Direct Ph.D. (ongoing)</b> | Indian Institute of Technology Mandi, India<br/>Advisor: Dr. Adarsh Patel; InfoComm Lab, School of Computing and Electrical Engineering.")
    line("<b>B.E., Electronics and Communication Engineering (2016)</b> | Manipur Institute of Technology, Manipur University. Gold Medallist.")
    section("Published journal and conference papers")
    line(f"{len(records)} verified publications. Reverse chronological by publication year.", small)
    for r in records:
        authors = ", ".join("<b>" + escape(a) + "</b>" if a.casefold() == "anuranjan jha" else escape(a) for a in r["authors"])
        text = authors + ". <b>" + escape(r["title"]) + "</b>. " + escape(r["venue"] or ("Journal article" if r["type"] == "journal-article" else "Conference paper")) + ", " + str(r["year"]) + ". " + f'<link href="{escape(doi_url(r["doi"]))}" color="#087A78">DOI: {escape(r["doi"])}</link>'
        story.append(KeepTogether([Paragraph(text, pub)]))
    section("Awards and recognition")
    line("<b>2025</b> Sanchar Mitra Recognition, Department of Telecommunications, Government of India, Himachal Pradesh LSA.<br/><b>2024</b> Best Poster Award, Early Research Forum, IEEE ANTS; IEEE Communications Society Conference Travel Grant.<br/><b>2016</b> B.E. Gold Medal, Manipur University.")
    section("Technical expertise and academic service")
    line("Statistical detection theory, probability, linear algebra, optimization, MATLAB, Python, Monte Carlo simulation and LaTeX. Teaching assistant at IIT Mandi; detailed teaching and professional service are listed on the academic website.")
    line(f'<link href="{SITE}reports/" color="#087A78">Technical report archive</link> (separate from the published-paper bibliography).', small)
    line("Publication metadata: public ORCID and Crossref records, synchronized " + escape(month) + ". Technical reports, preprints and unpublished DOI drafts are excluded.", small)
    def footer(canvas, document):
        canvas.saveState()
        w, _ = A4
        canvas.setStrokeColor(colors.HexColor("#DCE6E7")); canvas.line(43, 31, w-43, 31)
        canvas.setFont(regular, 8); canvas.setFillColor(muted)
        canvas.drawString(43, 19, "Anuranjan Jha | Academic CV")
        canvas.drawRightString(w-43, 19, "Page " + str(document.page))
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    feed = json.loads(Path("publications.json").read_text(encoding="utf-8"))
    records = records_from(feed)
    checked = dt.datetime.fromisoformat(feed["checked_at"].replace("Z", "+00:00"))
    month = checked.astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%B %Y")
    summary = {"orcid": ORCID, "checked_at": feed["checked_at"], "total": len(records),
               "journal_articles": sum(r["type"] == "journal-article" for r in records),
               "conference_papers": sum(r["type"] == "proceedings-article" for r in records),
               "by_year": dict(sorted(Counter(r["year"] for r in records).items(), reverse=True)),
               "recent": records[:3]}
    assert summary["journal_articles"] + summary["conference_papers"] == len(records)
    assert sum(summary["by_year"].values()) == len(records)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bib = bibtex(records)
    assert bib.count("\n@") == len(records)
    (args.out / "publications.bib").write_text(bib, encoding="utf-8")
    pdf_path = args.out / "Anuranjan-Jha-CV.pdf"
    pdf_cv(pdf_path, records, month)
    assert pdf_path.read_bytes().startswith(b"%PDF-") and pdf_path.stat().st_size > 2000
    print(f"Generated CV, BibTeX and verified publication statistics for {len(records)} publications.")


if __name__ == "__main__":
    main()
