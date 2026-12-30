# Anuranjan Jha — Academic Website

Live website: [anuranjan-jha.github.io](https://anuranjan-jha.github.io/)

## Automatic publication updates

No manual publication edits on GitHub are required for DOI-linked journal and conference articles discoverable through [ORCID (0009-0007-7657-2389)](https://orcid.org/0009-0007-7657-2389) and [Crossref](https://api.crossref.org/works?filter=orcid:0009-0007-7657-2389).

- The GitHub Actions workflow runs daily at 07:47 IST (02:17 UTC), on a push to main, or manually via [Actions](https://github.com/Anuranjan-Jha/anuranjan-jha.github.io/actions).
- It looks up the exact ORCID in Crossref, retrieves public ORCID works and enriches DOI records with Crossref metadata, checks authorship and publication type, and deduplicates by DOI.
- The generated publications.json is committed automatically and deployed with the academic homepage. Existing verified papers and report links are retained. Cached records remain available even during temporary API outages.
- The homepage shows every verified publication in a flat, newest-first list until the total exceeds 20. From 21 onward, the current and preceding IST calendar years are displayed by default; older years are available in year-wise dropdowns. Filters search the entire catalogue regardless of the display mode.
- Include your ORCID iD when submitting each manuscript and grant Crossref permission to auto-update your ORCID record when prompted. Papers lacking both the ORCID association and a public DOI-linked ORCID entry cannot be discovered reliably; indexing may take time.
- The feed uses anonymous public ORCID access; an optional GitHub Actions secret ORCID_READ_TOKEN can supply a registered read-public token if anonymous access becomes unavailable. Never store tokens in source files.
- A DOI-based workflow imports published journal articles and conference papers, not technical reports, preprints, draft Zenodo records or reserved DOIs. No registration or publication of new DOIs is performed.

## Add or revise a technical report

1. Open the [reports repository](https://github.com/Anuranjan-Jha/reports).
2. Upload the PDF in the next unused numbered report folder (e.g., an unused tr-005 or later folder). Use the existing folder and filename for revisions, and never upload a withheld manuscript into the public catalogue. Edit its README with the full title, authors and DOI status.
3. Commit to main. The report workflow rebuilds and deploys the catalogue.
4. The homepage fetches the live report catalogue on each visit. No separate homepage edit is needed. The dedicated publication and technical report pages, RSS and sitemap update on the next scheduled academic-site build. Keep filenames fixed for revisions so previously shared file URLs continue working. Each public report has one catalogue entry per report ID, even with multiple PDF links; duplicate or incomplete catalogue data preserves the last verified display. Separate genuinely distinct reports use separate IDs. The automatic publication-release gate for withheld reports is unchanged.

## Deployment and maintenance

GitHub Pages is deployed using .github/workflows/publications-and-pages.yml. The separate [report archive](https://anuranjan-jha.github.io/reports/) retains its own workflow and URLs. Research details, experience, awards and contact information are maintained in index.html. If scheduled workflows are disabled by GitHub inactivity rules, re-enable the workflow from the Actions tab.

The original [Google Sites academic page](https://sites.google.com/view/anuranjan-jha/) remains accessible.
