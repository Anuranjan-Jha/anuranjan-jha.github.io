/* Optional catalogue enhancements; the complete publication list is static HTML. */
(() => {
  "use strict";
  const root = document.querySelector(".publication-catalogue");
  if (!root) return;
  // Match the homepage's IST calendar-year default, even on a cached page.
  const current = Number(new Intl.DateTimeFormat("en-IN", {
    year:"numeric", timeZone:"Asia/Kolkata"
  }).format(new Date()));
  for (const group of root.querySelectorAll("details.publication-year-group")) {
    const year = Number(group.dataset.publicationYear);
    group.open = year >= current - 1 && year <= current;
  }
  // Read the existing verified public citation feed; no separate database.
  async function addCitationTools() {
    try {
      const response = await fetch("/resources/citations.json");
      if (!response.ok) return;
      const feed = await response.json();
      if (feed.orcid !== "0009-0007-7657-2389" || !feed.citations ||
          typeof feed.citations !== "object") return;
      for (const card of root.querySelectorAll("article.publication[data-doi]")) {
        const data = feed.citations[card.dataset.doi.toLowerCase()];
        if (!data || !["journal-article","proceedings-article"].includes(data.type) ||
            typeof data.bibtex !== "string" || !/^@(article|inproceedings)\{/.test(data.bibtex) ||
            data.bibtex.length > 30000) continue;
        const links = card.querySelector(".item-links");
        if (!links || links.querySelector(".citation-copy")) continue;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "citation-copy";
        button.textContent = "Copy BibTeX";
        button.setAttribute("aria-label", "Copy BibTeX for " + card.querySelector("h3 a").textContent);
        const status = document.createElement("span");
        status.className = "citation-status";
        status.setAttribute("role","status");
        const preview = document.createElement("pre");
        preview.className = "citation-preview";
        preview.textContent = data.bibtex;
        preview.hidden = true;
        preview.tabIndex = 0;
        preview.setAttribute("aria-label","BibTeX citation — select and copy");
        button.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(data.bibtex);
            status.textContent = "Copied";
            setTimeout(() => {status.textContent = "";}, 2000);
          } catch (_) {
            preview.hidden = false;
            preview.focus();
            status.textContent = "Select and copy the citation below.";
          }
        });
        links.append(button,status);
        links.after(preview);
      }
    } catch (_) { /* Static cards and individual BibTeX pages remain available. */ }
  }
  addCitationTools();
})();
