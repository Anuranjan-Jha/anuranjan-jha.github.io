# Anuranjan Jha — Academic Website

Live website: [anuranjan-jha.github.io](https://anuranjan-jha.github.io/)

This GitHub Pages repository hosts a responsive academic portfolio. The homepage is rendered from `index.html` on the `main` branch.

## Maintain the website

### Add or revise a technical report

1. Open the [reports repository](https://github.com/Anuranjan-Jha/reports).
2. Upload the PDF in the next unused numbered report folder (e.g., `tr-004`). Edit its README with the full title, authors and DOI status.
3. Commit to `main`. The report workflow rebuilds and deploys the catalogue.
4. The homepage fetches the live report catalogue on each visit. No separate homepage edit is needed. Renaming a PDF updates the catalogue link, but previously shared file URLs can break. Keep filenames fixed for revisions.

### Add a peer-reviewed paper

Edit the [GitHub profile README](https://github.com/Anuranjan-Jha/Anuranjan-Jha/blob/main/README.md) and append a verified DOI-linked publication row in the existing publication table using the same format:

`| YEAR | Venue | [Full title](https://doi.org/10.xxxx/identifier)<br>**Anuranjan Jha**, Coauthor |`

The homepage reads that public bibliography and adds new DOI-linked entries on each visit, deduplicating by DOI. The four verified papers already in the homepage are available even without JavaScript; updates to those four static entries, research details, experience, awards or contact information can be made directly in `index.html`.

### Deployment

GitHub Pages deploys the user website from the root of `main`. The `reports` project has its own separate deployment and retains the same report URLs. Do not publish reserved or draft DOIs unless the relevant authors and rights holders authorize publication.

The original [Google Sites academic page](https://sites.google.com/view/anuranjan-jha/) remains accessible.
