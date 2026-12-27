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
        if type(year) is not int or not 1900 <= year <= dt.date.today().year:
            continue
        authors = r.get("authors")
        if not isinstance(authors, list) or not authors or not all(isinstance(a, str) and clean(a) for a in authors):
            continue
        title, venue = clean(r.get("title")), clean(r.get("venue"))
        if title and venue:
            published_date = r.get("published_date", str(year))
            if not isinstance(published_date, str) or not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", published_date) or not published_date.startswith(str(year)):
                published_date = str(year)
            records[doi] = {"doi": doi, "year": year, "title": title, "venue": venue,
                            "type": r["type"], "authors": [clean(a) for a in authors],
                            "published_date": published_date}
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


def public_academic_tree():
    """Read the allowlisted, repository-owned public homepage as HTML."""
    from html.parser import HTMLParser

    class Element:
        def __init__(self, tag, attrs=()):
            self.tag, self.attrs, self.items = tag, dict(attrs), []

        def all(self, tag=None, cls=None, ident=None):
            found = []
            for child in self.items:
                if isinstance(child, Element):
                    if ((tag is None or child.tag == tag)
                            and (cls is None or cls in child.attrs.get("class", "").split())
                            and (ident is None or child.attrs.get("id") == ident)):
                        found.append(child)
                    found.extend(child.all(tag, cls, ident))
            return found

        def text(self):
            if self.tag == "br":
                return " / "
            return clean(" ".join(c.text() if isinstance(c, Element) else c for c in self.items))

        def one(self, tag=None, cls=None, ident=None):
            found = self.all(tag, cls, ident)
            if len(found) != 1:
                raise ValueError(f"Expected exactly one public CV element: {tag}, {cls}, {ident}")
            return found[0]

    class PublicHTML(HTMLParser):
        VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.root = Element("document")
            self.stack = [self.root]

        def handle_starttag(self, tag, attrs):
            node = Element(tag, attrs)
            self.stack[-1].items.append(node)
            if tag not in self.VOID:
                self.stack.append(node)

        def handle_startendtag(self, tag, attrs):
            self.stack[-1].items.append(Element(tag, attrs))

        def handle_endtag(self, tag):
            for idx in range(len(self.stack) - 1, 0, -1):
                if self.stack[idx].tag == tag:
                    del self.stack[idx:]
                    return

        def handle_data(self, data):
            self.stack[-1].items.append(data)

    parser = PublicHTML()
    parser.feed(Path("index.html").read_text(encoding="utf-8"))
    return parser.root


def pdf_cv(path, records, month):
    """Single public CV in the supplied classic ModernCV layout.

    Only published, verified DOI records and curated public academic data are
    read. The source-check date and automation metadata are deliberately not
    printed in the professional document. Private submission status and contact
    details are never included. Both former CV URLs serve these same bytes.
    """
    from reportlab.lib.enums import TA_RIGHT, TA_JUSTIFY
    from reportlab.pdfgen import canvas as pdfcanvas
    from reportlab.platypus import Flowable, Table, TableStyle

    root = public_academic_tree()
    home = root.one("section", ident="home")
    research = root.one("section", ident="research")
    experience = root.one("section", ident="experience")
    awards = root.one("section", ident="awards")
    if home.one("h1").text() != "Anuranjan Jha":
        raise ValueError("Unexpected public homepage identity")
    timelines = experience.all("ul", cls="timeline")
    service_items = experience.one("ul", cls="plain-list").all("li")
    award_cards = awards.all("article", cls="award")
    methods = research.one("div", cls="methods").all("span")
    if len(timelines) != 2 or not service_items or not award_cards or not methods:
        raise ValueError("Public academic profile is incomplete; preserve previous deployment")

    # Use the classic CV proportions: A4, restrained blue section rules,
    # right-aligned dates/labels, black body text and gray italic contact block.
    fonts = Path("/usr/share/fonts/truetype/dejavu")
    files = {"CV-Regular": "DejaVuSans.ttf", "CV-Bold": "DejaVuSans-Bold.ttf", "CV-Italic": "DejaVuSans-Oblique.ttf", "CV-BoldItalic": "DejaVuSans-BoldOblique.ttf"}
    if all((fonts / f).exists() for f in files.values()):
        for font, filename in files.items():
            pdfmetrics.registerFont(TTFont(font, str(fonts / filename)))
        pdfmetrics.registerFontFamily("CV-Regular", normal="CV-Regular", bold="CV-Bold", italic="CV-Italic", boldItalic="CV-BoldItalic")
        regular, bold, italic = "CV-Regular", "CV-Bold", "CV-Italic"
    else:
        raise RuntimeError("Required classic CV fonts missing; do not change the layout or deploy")
    ink, blue, gray = colors.black, colors.HexColor("#326CB2"), colors.HexColor("#797979")
    margin = 26
    width = A4[0] - 2 * margin - 12
    hint = 79
    gap = 9
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=margin, rightMargin=margin,
                            topMargin=31, bottomMargin=32, title="Anuranjan Jha - Curriculum Vitae",
                            author="Anuranjan Jha", subject="Wireless communications and signal processing", invariant=1)
    name = ParagraphStyle("ClassicName", fontName=regular, fontSize=30.3, leading=37, textColor=ink, spaceAfter=9)
    title = ParagraphStyle("ClassicTitle", fontName=italic, fontSize=15.2, leading=16.7, textColor=gray, spaceAfter=1)
    contact = ParagraphStyle("ClassicContact", fontName=italic, fontSize=9.4, leading=12, alignment=TA_RIGHT, textColor=gray)
    body = ParagraphStyle("ClassicBody", fontName=regular, fontSize=10.25, leading=13.1, textColor=ink, alignment=TA_LEFT, spaceAfter=0)
    label = ParagraphStyle("ClassicLabel", fontName=regular, fontSize=9.5, leading=12.5, textColor=ink, alignment=TA_RIGHT)
    subhead = ParagraphStyle("ClassicSubheading", fontName=regular, fontSize=12.4, leading=15.0, textColor=blue)
    cite_style = ParagraphStyle("ClassicCitation", parent=body, fontSize=9.8, leading=12.4)
    bullets = ParagraphStyle("ClassicBullets", parent=body, leading=13.1)

    def href(url, text, color="#000000"):
        return f'<link href="{escape(url, {chr(34): "&quot;"})}" color="{color}">{escape(text)}</link>'

    class Section(Flowable):
        def __init__(self, text):
            super().__init__()
            self.text, self.width, self.height = text, width, 21
            self.spaceBefore, self.spaceAfter, self.keepWithNext = 10, 2, True
        def wrap(self, availWidth, availHeight):
            return self.width, self.height
        def draw(self):
            c = self.canv
            c.setFillColor(blue)
            c.rect(0, 8.2, hint - gap, 4.5, stroke=0, fill=1)
            c.setFont(regular, 14.8)
            c.drawString(hint + gap, 5.5, self.text)

    # A single, consistent header rather than a separate industry design.
    role = home.one("p", cls="overline").text().split(" · ", 1)[0]
    left = [Paragraph("Anuranjan Jha", name), Paragraph(escape(role), title), Paragraph("Wireless Communications &amp; Signal Processing", title)]
    right = [Paragraph("InfoComm Lab, SCEE, IIT Mandi<br/>Himachal Pradesh, India", contact),
             Paragraph(href("mailto:d20008@students.iitmandi.ac.in", "d20008@students.iitmandi.ac.in", "#797979"), contact),
             Paragraph(href("https://www.linkedin.com/in/anuranjanjha/", "LinkedIn", "#797979") + " &nbsp; " + href("https://github.com/Anuranjan-Jha", "GitHub", "#797979"), contact),
             Paragraph(href("https://scholar.google.com/citations?user=zMdhWm8AAAAJ", "Google Scholar", "#797979"), contact),
             Paragraph(href(SITE, "Academic Website", "#797979") + " &nbsp; " + href("https://orcid.org/" + ORCID, "ORCID", "#797979"), contact)]
    header = Table([[left, right]], colWidths=[width * .64, width * .36], hAlign="LEFT")
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    story = [header, Spacer(1, 12)]

    def section(text):
        story.append(Section(text))

    def row(when, markup, style=body, keep_next=False):
        item = Table([[Paragraph(escape(when).replace(" / ", "<br/>"), label), Paragraph(markup, style)]],
                     colWidths=[hint, width - hint], hAlign="LEFT")
        item.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("LEFTPADDING", (0, 0), (0, 0), 0), ("RIGHTPADDING", (0, 0), (0, 0), gap),
                                 ("LEFTPADDING", (1, 0), (1, 0), gap), ("RIGHTPADDING", (1, 0), (1, 0), 0),
                                 ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        if keep_next:
            item.keepWithNext = True
        story.append(item)

    section("Research Profile")
    row("", escape(role) + " in wireless communications and statistical signal processing, specializing in physical-layer detection, multi-antenna receiver algorithms, stochastic RF signal modeling, and optimization for ambient backscatter and IRS/RIS-assisted communication systems. Experienced in analytical performance evaluation and MATLAB-based simulations.")

    section("Education")
    education_entries = timelines[0].all("li")
    if not education_entries:
        raise ValueError("Missing public education entries")
    for entry in education_entries:
        degree = entry.one("strong").text()
        when = entry.one("time").text()
        details = [p.text() for p in entry.all("p") if p.text() and "Gold Medal" not in p.text()]
        # The date ranges are supplied in the user's CV; the public site's
        # later changed status takes priority over these two established dates.
        if degree.startswith("Direct Ph.D.") and when == "Current":
            when = "2020–Present"
            degree = "Ph.D. in Signal Processing & Communications, IIT Mandi"
            aff = home.one("p", cls="affiliation").text().split("Advisor:", 1)
            if len(aff) == 2:
                details.append("Advisor: " + aff[1].strip())
        elif degree.startswith("B.E.") and when == "2016":
            when = "2012–2016"
        row(when, "<b>" + escape(degree) + "</b>" + ("<br/>" + "<br/>".join(escape(p) for p in details) if details else ""))

    section("Technical Expertise")
    row("Signal processing", "Statistical signal processing, detection and estimation theory, Neyman-Pearson and likelihood-ratio tests, multi-antenna receiver processing, covariance modeling, and ROC analysis.")
    row("Wireless systems", "Physical-layer signal detection, multi-antenna systems (MIMO/MISO), ambient backscatter communication (AmBC), and IRS/RIS-assisted communications.")
    row("Applied mathematics", "Probability and statistics, stochastic processes, linear algebra and matrix theory, and mathematical optimization.")
    redundant = {"detection theory", "probability & random processes", "linear algebra", "optimization"}
    tools = [escape(m.text()) for m in methods if m.text().casefold() not in redundant]
    if tools:
        row("Methods & tools", "; ".join(tools) + ".")

    section("Doctoral Research Experience")
    row("2020–Present" if home.one("p", cls="overline").text().startswith("Ph.D. Research Scholar") else "", "<b>Ph.D. Research Scholar</b>, <i>InfoComm Lab, IIT Mandi</i>", keep_next=True)
    for item in [
        "Design and analyze statistical detectors for AmBC receivers under correlated and nonzero-mean ambient RF source signals; derive analytical performance measures.",
        "Investigate multi-antenna RF source, tag and reader detection under spatial and temporal source correlation, including covariance-based receiver processing.",
        "Develop receiver algorithms and IRS/RIS phase optimization for correlated ambient signals.",
        "Validate detection performance analytically and via MATLAB-based Monte Carlo simulations."
    ]:
        row("", '<font color="#326CB2">○</font> ' + escape(item), bullets)

    award_start = len(story)
    section("Honors, Awards & Recognitions")
    def year(card):
        found = re.search(r"\b(?:19|20)\d{2}\b", card.one("time").text())
        return int(found.group()) if found else 0
    for card in sorted(award_cards, key=year, reverse=True):
        row(str(year(card)) if year(card) else card.one("time").text(), "<b>" + escape(card.one("h3").text()) + "</b>, " + escape(card.one("p").text()))
    story[award_start:] = [KeepTogether(story[award_start:])]

    section("Research Publications")
    # Bibliographic details of the established four papers are supplied in the
    # reference CV. Later publications use verified feed fields only.
    known_citations = {
        "10.1109/ants63515.2024.10898371": ("Proc. IEEE ANTS", "IIT Guwahati, India, Dec. 2024, pp. 1–3", 1),
        "10.1109/eucnc/6gsummit63408.2025.11036936": ("Proc. EuCNC/6G Summit", "Poznań, Poland, 2025, pp. 589–594", 2),
        "10.1109/spcom71105.2026.11622949": ("Proc. SPCOM", "Bengaluru, India, 2026, pp. 1–5", 3),
        "10.1109/pimrc69400.2026.11711672": ("Proc. IEEE PIMRC", "Singapore, 2026, pp. 1–6", 4)
    }
    def author(a):
        aliases = {"anuranjan jha": "A. Jha", "adarsh patel": "A. Patel", "vidhi desai": "V. Desai"}
        rendered = escape(aliases.get(a.casefold(), a))
        return "<b>" + rendered + "</b>" if a.casefold() == "anuranjan jha" else rendered
    seq = 0
    for kind, title_text in (("journal-article", "Published Journal Papers"), ("proceedings-article", "Published Conference Papers")):
        group = [r for r in records if r["type"] == kind]
        if not group:
            continue
        row("", title_text, subhead, keep_next=True)
        for r in sorted(group, key=lambda x: (x["year"], known_citations.get(x["doi"], ("", "", 999))[2], x["title"].casefold())):
            seq += 1
            names = [author(a) for a in r["authors"]]
            authors = names[0] if len(names) == 1 else (" and ".join(names) if len(names) == 2 else ", ".join(names[:-1]) + ", and " + names[-1])
            meta = known_citations.get(r["doi"])
            venue = escape(meta[0] if meta else r["venue"] or ("Journal article" if kind == "journal-article" else "Conference paper"))
            details = escape(meta[1] if meta else str(r["year"]))
            citation = authors + ', “' + escape(r["title"]) + ',” <i>' + venue + '</i>, ' + details + ', doi: ' + href(doi_url(r["doi"]), r["doi"]) + '.'
            row(f"[{seq}]", citation, cite_style)
    if seq != len(records):
        raise ValueError("Verified publication count mismatch")

    section("Professional Service")
    row("Peer reviewer", "; ".join(escape(s.text()) for s in service_items) + ".")

    section("Additional Experience & Engagement")
    courses = []
    years = []
    for entry in timelines[1].all("li"):
        course = entry.one("strong").text()
        if course and course not in courses:
            courses.append(course)
        years.extend(int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", entry.one("time").text()))
    if courses:
        when = (str(min(years)) + "–" + str(max(years))) if years and min(years) != max(years) else (str(years[0]) if years else "")
        row(when, "<b>Teaching Assistant</b>, <i>Indian Institute of Technology Mandi</i><br/>" + "Teaching support in " + "; ".join(escape(c) for c in courses) + ".")

    # Match the reference's unobtrusive page number rather than a generated
    # disclaimer/footer. The PDF contains selectable text and clickable links.
    class NumberedCanvas(pdfcanvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_states = []
        def showPage(self):
            self._saved_states.append(dict(self.__dict__))
            self._startPage()
        def save(self):
            total = len(self._saved_states)
            for state in self._saved_states:
                self.__dict__.update(state)
                self.setFont(italic, 9)
                self.setFillColor(gray)
                self.drawRightString(A4[0] - margin, 17, f"{self._pageNumber}/{total}")
                pdfcanvas.Canvas.showPage(self)
            pdfcanvas.Canvas.save(self)
    doc.build(story, canvasmaker=NumberedCanvas)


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
               "recent": sorted(records, key=lambda r: (r["published_date"], r["title"].casefold()), reverse=True)[:3]}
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
    # Compatibility for any already-shared link: one canonical CV, exact same PDF bytes.
    legacy_path = args.out / "Anuranjan-Jha-Industry-Resume.pdf"
    legacy_path.write_bytes(pdf_path.read_bytes())
    assert legacy_path.read_bytes() == pdf_path.read_bytes()
    print(f"Generated unified CV, BibTeX and verified publication statistics for {len(records)} publications.")


if __name__ == "__main__":
    main()
