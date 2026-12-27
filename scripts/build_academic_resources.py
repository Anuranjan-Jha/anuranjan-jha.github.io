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
    """Classic academic-CV layout; only public, allowlisted academic data.

    The existing verified DOI feed supplies publications. The repository's
    own public index.html supplies academic profile, education, research,
    awards, teaching, service and talks. No unrestricted web scraping,
    private files, submission statuses or DOI-registry writes are involved.
    A missing required section aborts deployment rather than dropping content.
    """
    from html.parser import HTMLParser
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.platypus import Table, TableStyle

    root = public_academic_tree()
    home = root.one("section", ident="home")
    research = root.one("section", ident="research")
    experience = root.one("section", ident="experience")
    awards = root.one("section", ident="awards")
    news = root.one("section", ident="news")
    if home.one("h1").text() != "Anuranjan Jha":
        raise ValueError("Unexpected academic homepage identity")
    timelines = experience.all("ul", cls="timeline")
    research_cards = research.all("article", cls="research-card")
    awards_cards = awards.all("article", cls="award")
    service_items = experience.one("ul", cls="plain-list").all("li")
    talks = news.one("ul", cls="news-list").all("li")
    if len(timelines) != 2 or not research_cards or not awards_cards or not service_items or not talks:
        raise ValueError("Unexpected public CV section structure; preserving previous deployment")

    fonts = Path("/usr/share/fonts/truetype/dejavu")
    font_files = {"CV-Regular": "DejaVuSans.ttf", "CV-Bold": "DejaVuSans-Bold.ttf", "CV-Italic": "DejaVuSans-Oblique.ttf", "CV-BoldItalic": "DejaVuSans-BoldOblique.ttf"}
    if all((fonts / name).exists() for name in font_files.values()):
        for font, filename in font_files.items():
            pdfmetrics.registerFont(TTFont(font, str(fonts / filename)))
        pdfmetrics.registerFontFamily("CV-Regular", normal="CV-Regular", bold="CV-Bold", italic="CV-Italic", boldItalic="CV-BoldItalic")
        regular, bold = "CV-Regular", "CV-Bold"
    else:
        regular, bold = "Helvetica", "Helvetica-Bold"
    ink = colors.HexColor("#22272E")
    blue = colors.HexColor("#17629B")
    muted = colors.HexColor("#5C6873")
    rule = colors.HexColor("#CAD8E4")
    margin = 36
    content_width = A4[0] - 2 * margin - 12
    label_width = 101
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=margin, rightMargin=margin,
                            topMargin=35, bottomMargin=43, title="Anuranjan Jha - Academic CV",
                            author="Anuranjan Jha", subject="Academic curriculum vitae", invariant=1)
    name = ParagraphStyle("CVName", fontName=regular, fontSize=29, leading=35, textColor=ink, spaceAfter=4)
    subtitle = ParagraphStyle("CVSubtitle", fontName=regular, fontSize=11.4, leading=15.8, textColor=blue, spaceAfter=3)
    contact = ParagraphStyle("CVContact", fontName=regular, fontSize=8.8, leading=13, alignment=TA_RIGHT, textColor=muted)
    heading = ParagraphStyle("CVHeading", fontName=bold, fontSize=14, leading=18, textColor=blue, spaceBefore=11, spaceAfter=5, keepWithNext=True)
    subhead = ParagraphStyle("CVSubheading", parent=heading, fontSize=10.5, leading=14, spaceBefore=7, spaceAfter=4)
    body = ParagraphStyle("CVBody", fontName=regular, fontSize=10.2, leading=14.1, textColor=ink, spaceAfter=4)
    label = ParagraphStyle("CVLabel", fontName=regular, fontSize=9.0, leading=12.5, textColor=blue, alignment=TA_RIGHT)
    note = ParagraphStyle("CVNote", parent=body, fontSize=8.7, leading=12.0, textColor=muted)
    paper = ParagraphStyle("CVPaper", parent=body, fontSize=9.8, leading=13.6)

    def link(url, title):
        return f'<link href="{escape(url, {chr(34): "&quot;"})}" color="#17629B">{escape(title)}</link>'

    story = []
    left = [Paragraph("Anuranjan <b>Jha</b>", name),
            Paragraph(escape(home.one("p", cls="overline").text()), subtitle),
            Paragraph(escape(home.one("p", cls="tagline").text()), subtitle)]
    right = [Paragraph("InfoComm Lab, SCEE, IIT Mandi<br/>Himachal Pradesh, India", contact),
             Paragraph(link("mailto:d20008@students.iitmandi.ac.in", "d20008@students.iitmandi.ac.in"), contact),
             Paragraph(link(SITE, "Academic website") + " &nbsp; | &nbsp; " + link("https://github.com/Anuranjan-Jha", "GitHub"), contact),
             Paragraph(link("https://scholar.google.com/citations?user=zMdhWm8AAAAJ", "Google Scholar") + " &nbsp; | &nbsp; " + link("https://www.linkedin.com/in/anuranjanjha/", "LinkedIn"), contact),
             Paragraph(link("https://orcid.org/" + ORCID, "ORCID " + ORCID), contact)]
    header = Table([[left, right]], colWidths=[content_width * .56, content_width * .44], hAlign="LEFT")
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story.extend([header, HRFlowable(width="100%", thickness=1.2, color=blue, spaceAfter=7)])

    def section(title):
        story.append(Paragraph(title, heading))

    def row(when, content, style=body):
        entry = Table([[Paragraph(escape(when).replace(" / ", "<br/>"), label), Paragraph(content, style)]],
                      colWidths=[label_width, content_width - label_width], hAlign="LEFT")
        entry.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("LEFTPADDING", (0, 0), (0, 0), 0),
                                  ("RIGHTPADDING", (0, 0), (0, 0), 8),
                                  ("LEFTPADDING", (1, 0), (1, 0), 10),
                                  ("RIGHTPADDING", (1, 0), (1, 0), 0),
                                  ("TOPPADDING", (0, 0), (-1, -1), 1),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        story.append(entry)

    def item(node):
        when = node.one("time").text()
        text = "<b>" + escape(node.one("strong").text()) + "</b>"
        detail = [escape(p.text()) for p in node.all("p") if p.text()]
        if detail:
            text += "<br/>" + "<br/>".join(detail)
        row(when, text)

    section("Research Profile")
    row("", escape(home.one("p", cls="intro").text()))
    section("Education")
    for i, entry in enumerate(timelines[0].all("li")):
        when = entry.one("time").text()
        details = [escape(p.text()) for p in entry.all("p") if p.text()]
        if i == 0:
            affiliation = home.one("p", cls="affiliation").text()
            advisor = affiliation.split("Advisor:", 1)
            if len(advisor) == 2 and advisor[1].strip():
                details.append("Advisor: " + escape(advisor[1].strip()))
        row(when, "<b>" + escape(entry.one("strong").text()) + "</b>" + ("<br/>" + "<br/>".join(details) if details else ""))
    section("Technical Expertise")
    methods = research.one("div", cls="methods").all("span")
    if not methods:
        raise ValueError("Public research methods are missing")
    row("Methods & tools", "; ".join(escape(m.text()) for m in methods) + ".")
    section("Doctoral Research Experience")
    for card in research_cards:
        row("", "<b>" + escape(card.one("h3").text()) + "</b><br/>" + escape(card.one("p").text()))
    awards_start = len(story)
    section("Honors, Awards &amp; Recognition")
    def award_year(card):
        date = card.one("time").text()
        match = re.search(r"\b(?:19|20)\d{2}\b", date)
        return int(match.group()) if match else 0
    for card in sorted(awards_cards, key=award_year, reverse=True):
        row(card.one("time").text(), "<b>" + escape(card.one("h3").text()) + "</b><br/>" + escape(card.one("p").text()))

    story[awards_start:] = [KeepTogether(story[awards_start:])]

    section("Research Publications")
    seq = 0
    for typ, group in (("journal-article", "Published Journal Papers"), ("proceedings-article", "Published Conference Papers")):
        selected = [r for r in records if r["type"] == typ]
        if not selected:
            continue
        story.append(Paragraph(group, subhead))
        for r in selected:
            seq += 1
            names = ", ".join("<b>" + escape(a) + "</b>" if a.casefold() == "anuranjan jha" else escape(a) for a in r["authors"])
            venue = escape(r["venue"] or group)
            citation = names + '. “' + escape(r["title"]) + ',” <i>' + venue + '</i>, ' + str(r["year"]) + ". " + link(doi_url(r["doi"]), "doi: " + r["doi"])
            row(f"[{seq}]", citation, paper)
    if seq != len(records):
        raise ValueError("CV publication count mismatch")
    row("", link(SITE + "reports/", "Public technical report archive") + " (separate from peer-reviewed publications).", note)

    section("Professional Service")
    row("Peer reviewer", "; ".join(escape(s.text()) for s in service_items) + ".")
    teaching_start = len(story)
    section("Teaching Experience")
    story.append(Paragraph("Teaching assistant, IIT Mandi", subhead))
    for entry in timelines[1].all("li"):
        item(entry)
    story[teaching_start:] = [KeepTogether(story[teaching_start:])]

    section("Selected Academic Activities")
    for entry in talks:
        item(entry)
    row("Sources", "Publication metadata: public ORCID and Crossref records (" + escape(month) + "). Profile sections: " + link(SITE, "public academic homepage") + ". Unpublished manuscripts, reserved DOI drafts and private contact details are excluded.", note)

    def footer(canvas, document):
        canvas.saveState()
        w, _ = A4
        canvas.setStrokeColor(rule)
        canvas.line(margin, 30, w - margin, 30)
        canvas.setFont(regular, 8)
        canvas.setFillColor(muted)
        canvas.drawString(margin, 17, "Anuranjan Jha | Academic CV")
        canvas.drawRightString(w - margin, 17, "Page " + str(document.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def industry_resume(path, records, month):
    """One-column, industry-oriented public resume with verified publication updates.

    Engineering experience is curated from demonstrated public research; no
    invented benchmark improvements, proprietary skills or manuscript statuses.
    The verified source and selected publications are refreshed automatically.
    Education, methods and selected honors come from the public homepage.
    """
    root = public_academic_tree()
    home = root.one("section", ident="home")
    education = root.one("section", ident="experience").all("ul", cls="timeline")
    methods = root.one("section", ident="research").one("div", cls="methods").all("span")
    awards = root.one("section", ident="awards").all("article", cls="award")
    if home.one("h1").text() != "Anuranjan Jha" or not education or not methods or not awards:
        raise ValueError("Public industry resume data incomplete")

    # Reuse the Unicode font family registered by pdf_cv; keep the PDF text
    # selectable and reading order linear for recruitment/ATS systems.
    regular = "CV-Regular" if "CV-Regular" in pdfmetrics.getRegisteredFontNames() else "Helvetica"
    bold = "CV-Bold" if regular == "CV-Regular" else "Helvetica-Bold"
    blue = colors.HexColor("#174F74")
    ink = colors.HexColor("#17242D")
    muted = colors.HexColor("#485967")
    rule = colors.HexColor("#CBD6DD")
    margin = 37
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=margin, rightMargin=margin,
                            topMargin=31, bottomMargin=34, title="Anuranjan Jha - Wireless R&D Resume",
                            author="Anuranjan Jha", subject="Wireless physical-layer research and algorithm development", invariant=1)
    name = ParagraphStyle("IndustryName", fontName=bold, fontSize=24, leading=29, textColor=ink, spaceAfter=3)
    title = ParagraphStyle("IndustryTitle", fontName=regular, fontSize=11.2, leading=14.8, textColor=blue, spaceAfter=4)
    contact = ParagraphStyle("IndustryContact", fontName=regular, fontSize=8.7, leading=12, textColor=muted, spaceAfter=2)
    heading = ParagraphStyle("IndustryHeading", fontName=bold, fontSize=11.5, leading=14.7, textColor=blue,
                             spaceBefore=8, spaceAfter=4, keepWithNext=True)
    body = ParagraphStyle("IndustryBody", fontName=regular, fontSize=9.9, leading=13.2, textColor=ink, spaceAfter=3.5)
    bullet = ParagraphStyle("IndustryBullet", parent=body, leftIndent=10, firstLineIndent=-10, spaceAfter=3.2)
    cite = ParagraphStyle("IndustryCitation", parent=body, fontSize=9.15, leading=12, spaceAfter=4)
    small = ParagraphStyle("IndustrySmall", parent=contact, fontSize=8.2, leading=11, spaceAfter=1)

    def link(url, text):
        return f'<link href="{escape(url, {chr(34): "&quot;"})}" color="#174F74">{escape(text)}</link>'

    story = [Paragraph("Anuranjan Jha", name),
             Paragraph("Wireless R&amp;D | PHY-Layer Signal Processing | Receiver Algorithm Development", title),
             Paragraph(escape(home.one("p", cls="overline").text()) + " &nbsp; | &nbsp; Himachal Pradesh, India &nbsp; | &nbsp; " + link("mailto:d20008@students.iitmandi.ac.in", "d20008@students.iitmandi.ac.in"), contact),
             Paragraph(link(SITE, "Website") + " &nbsp; | &nbsp; " + link("https://github.com/Anuranjan-Jha", "GitHub") + " &nbsp; | &nbsp; " + link("https://www.linkedin.com/in/anuranjanjha/", "LinkedIn") + " &nbsp; | &nbsp; " + link("https://scholar.google.com/citations?user=zMdhWm8AAAAJ", "Google Scholar") + " &nbsp; | &nbsp; " + link("https://orcid.org/" + ORCID, "ORCID"), contact),
             HRFlowable(width="100%", thickness=.9, color=rule, spaceBefore=3, spaceAfter=2)]

    def section(text):
        story.append(Paragraph(text, heading))

    def line(markup, style=body):
        story.append(Paragraph(markup, style))

    def point(markup):
        line("• " + markup, bullet)

    section("PROFESSIONAL SUMMARY")
    line("Doctoral researcher in statistical signal processing and wireless communications, specializing in physical-layer detector design, multi-antenna ambient backscatter communications (AmBC), correlated RF signal models and IRS/RIS-assisted systems. Combines mathematical analysis, algorithm development and MATLAB-based numerical validation.")
    section("TECHNICAL SKILLS")
    line("<b>Wireless systems:</b> AmBC, MIMO/MISO, multi-antenna receiver processing, correlated RF sources, IRS/RIS phase optimization.")
    line("<b>Signal processing:</b> Statistical detection and estimation, Neyman-Pearson and likelihood-ratio tests, covariance modeling, ROC and performance analysis.")
    line("<b>Methods and software:</b> " + "; ".join(escape(m.text()) for m in methods) + ".")
    section("RESEARCH &amp; ALGORITHM DEVELOPMENT")
    line("<b>Doctoral Research Scholar | InfoComm Lab, IIT Mandi</b>")
    point("Designed statistical detectors for correlated RF source signals at multi-antenna AmBC receivers; analyzed detection and false-alarm probabilities and receiver operating characteristics.")
    point("Modeled spatial and temporal RF-source correlation in multi-antenna source, tag and reader systems using stochastic and covariance-based signal models.")
    point("Investigated receiver design, linear combining and IRS/RIS phase-shift optimization for correlated ambient signals in energy-efficient wireless links.")
    point("Validated analytical performance measures through MATLAB Monte Carlo simulations and numerical evaluation of receiver algorithms.")
    section("EDUCATION")
    for entry in education[0].all("li"):
        details = [escape(p.text()) for p in entry.all("p") if p.text()]
        text = "<b>" + escape(entry.one("strong").text()) + "</b> | " + escape(entry.one("time").text())
        if details:
            text += " — " + "; ".join(details)
        line(text)
    section("SELECTED PUBLICATIONS")
    journals = sum(r["type"] == "journal-article" for r in records)
    conferences = len(records) - journals
    line(f"{len(records)} verified published papers ({journals} journal, {conferences} conference). Recent selections; " + link(SITE + "#publications", "full bibliography") + ".", small)
    # Abbreviations are restricted to the four already-verified venue/DOI pairs.
    short_venue = {"10.1109/pimrc69400.2026.11711672": "IEEE PIMRC",
                   "10.1109/spcom71105.2026.11622949": "SPCOM",
                   "10.1109/eucnc/6gsummit63408.2025.11036936": "EuCNC / 6G Summit",
                   "10.1109/ants63515.2024.10898371": "IEEE ANTS"}
    selections = sorted(records, key=lambda r: (-r["year"], r["type"] != "journal-article", r["title"].casefold()))[:4]
    for r in selections:
        venue = short_venue.get(r["doi"], r["venue"] or ("Journal article" if r["type"] == "journal-article" else "Conference paper"))
        # Display the published title exactly, with a clickable DOI label.
        line("<b>" + escape(r["title"]) + "</b> — " + escape(venue) + ", " + str(r["year"]) + ". " + link(doi_url(r["doi"]), "DOI"), cite)
    section("HONORS &amp; RECOGNITION")
    def year(card):
        match = re.search(r"\b(?:19|20)\d{2}\b", card.one("time").text())
        return int(match.group()) if match else 0
    recent_awards = sorted(awards, key=year, reverse=True)[:4]
    # Keep compact descriptions; recognition is not automatically inferred.
    line("; ".join(escape(card.one("h3").text()) + (f" ({year(card)})" if year(card) else "") for card in recent_awards) + ".")
    line("<b>Technical portfolio:</b> " + link(SITE + "reports/", "Public technical reports") + " | " + link(SITE + "resources/Anuranjan-Jha-CV.pdf", "Full academic CV") + ".", small)
    line("Publication metadata synchronized from public ORCID/Crossref records: " + escape(month) + ".", small)

    def page_footer(canvas, document):
        canvas.saveState()
        width, _ = A4
        canvas.setStrokeColor(rule)
        canvas.line(margin, 27, width - margin, 27)
        canvas.setFont(regular, 7.6)
        canvas.setFillColor(muted)
        canvas.drawString(margin, 15, "Anuranjan Jha | Wireless Research & Development")
        canvas.drawRightString(width - margin, 15, str(document.page))
        canvas.restoreState()
        if document.page > 2:
            raise ValueError("Industry resume exceeds two pages; review public metadata lengths")

    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)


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
    industry_path = args.out / "Anuranjan-Jha-Industry-Resume.pdf"
    industry_resume(industry_path, records, month)
    assert industry_path.read_bytes().startswith(b"%PDF-") and industry_path.stat().st_size > 2000
    print(f"Generated CV, industry resume, BibTeX and verified publication statistics for {len(records)} publications.")


if __name__ == "__main__":
    main()
