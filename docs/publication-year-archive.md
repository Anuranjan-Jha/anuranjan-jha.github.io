# Editing the publication year archive

The homepage and publication catalogues display all papers without dropdowns until the relevant count exceeds 20. The all-publications catalogue uses the combined total; conference-only and journal-only pages use their individual totals. Above 20, verified papers are grouped by publication year. The current and preceding calendar years (Asia/Kolkata) are expanded on page load; older years are collapsed. Each heading can be expanded or collapsed manually. Searching or selecting a year, publication type or topic opens matching sections and hides nonmatching sections. Clearing filters restores the prior open/closed choices.

## Editable source files

- [index.html](../index.html): homepage content, original publication cards, filters and existing public-feed refresh.
- [assets/publication-cards.css](../assets/publication-cards.css): shared card layout for the homepage and all publication catalogues.
- [assets/publication-catalogue.js](../assets/publication-catalogue.js): catalogue year defaults and BibTeX copying from the existing citation feed.
- [assets/publication-years.css](../assets/publication-years.css): year heading spacing, colors, disclosure arrow, and responsive styling. The existing website theme variables are reused.
- [assets/publication-years.js](../assets/publication-years.js): browser-side year grouping, default expanded years, and filter behavior.
- [scripts/build_site_extras.py](../scripts/build_site_extras.py): the `group_publications_by_year` and `static_publications` functions generate the matching static HTML for visitors and crawlers, even without JavaScript.
- [.github/workflows/publications-and-pages.yml](../.github/workflows/publications-and-pages.yml): existing daily verified-publication sync and GitHub Pages deployment.

To change the number of automatically expanded years, update both the Python `current_year - 1` rule and JavaScript `current - 1` rule. Do not edit output in `_site/`; the next build regenerates it.

For wording or links on hand-curated publication cards, edit the corresponding `<article class="publication"...>` in `index.html`. Do not manually add unverified papers or change a DOI. New verified ORCID/Crossref records are imported, grouped and counted automatically by the existing workflow. The CV, technical reports, individual publication pages and DOI registration are independent of the year layout.

The homepage archive is presentation-only: it never deletes records, changes the bibliography, or submits a DOI.
