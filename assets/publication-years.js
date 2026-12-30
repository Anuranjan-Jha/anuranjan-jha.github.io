/* Publication archive behavior, independent of the ORCID/Crossref feed.
   Static layout is produced by group_publications_by_year() in
   scripts/build_site_extras.py. Keep the cutoff and default-opening rules aligned. */
(() => {
  "use strict";
  const ARCHIVE_THRESHOLD = 20;
  const state = new WeakMap();
  const groups = list => Array.from(list.children).filter(
    node => node.matches("details.publication-year-group")
  );

  function currentYearIST() {
    return Number(new Intl.DateTimeFormat("en-IN", {
      year: "numeric", timeZone: "Asia/Kolkata"
    }).format(new Date()));
  }

  // Current and previous calendar years are open. No fixed dates to edit.
  function defaultOpen(year) {
    const current = currentYearIST();
    return Number(year) >= current - 1 && Number(year) <= current;
  }

  function createGroup(year) {
    const details = document.createElement("details");
    details.className = "publication-year-group";
    details.dataset.publicationYear = year;

    const summary = document.createElement("summary");
    const title = document.createElement("span");
    title.className = "publication-year-title";
    title.textContent = year;
    const count = document.createElement("span");
    count.className = "publication-year-count";
    summary.append(title, count);

    const body = document.createElement("div");
    body.className = "publication-year-items";
    details.append(summary, body);
    details.open = defaultOpen(year);
    return details;
  }

  function group(list, cards) {
    // Count the full verified catalogue, not the currently filtered matches.
    // Up to and including 20 papers, retain the original flat list.
    if (cards.length <= ARCHIVE_THRESHOLD) {
      list.replaceChildren(...cards);
      state.delete(list);
      return;
    }
    let settings = state.get(list);
    const firstRender = !settings;
    if (firstRender) {
      settings = { beforeFilter: null };
      state.set(list, settings);
    }
    const existing = new Map(groups(list).map(g => [g.dataset.publicationYear, g]));
    const byYear = new Map();

    // Cards are already sorted newest-first by the existing citation logic.
    for (const card of cards) {
      const year = card.dataset.year;
      if (!/^\d{4}$/.test(year)) continue;
      if (!byYear.has(year)) byYear.set(year, []);
      byYear.get(year).push(card);
    }
    const ordered = [];
    for (const year of [...byYear.keys()].sort((a,b) => Number(b)-Number(a))) {
      const details = existing.get(year) || createGroup(year);
      // First page load uses today's IST year, even if a cached static page is older.
      if (firstRender) details.open = defaultOpen(year);
      details.querySelector(".publication-year-items").append(...byYear.get(year));
      ordered.push(details);
    }
    // Retain DOM nodes and their copy controls, NEW badges and links.
    list.replaceChildren(...ordered);
  }

  function updateVisibility(list, filtered) {
    const sections = groups(list);
    if (!sections.length) {
      state.delete(list);
      return; // The existing per-card filters handle the flat list.
    }
    if (!state.has(list)) state.set(list, { beforeFilter: null });
    const settings = state.get(list);

    // Preserve a reader's manually opened archives when filters are cleared.
    if (filtered && settings.beforeFilter === null) {
      settings.beforeFilter = new Map(sections.map(g => [g.dataset.publicationYear, g.open]));
    }

    for (const details of sections) {
      const cards = [...details.querySelectorAll("article.publication[data-doi]")];
      const matches = cards.filter(card => !card.hidden).length;
      details.hidden = matches === 0;
      const n = filtered ? matches : cards.length;
      details.querySelector(".publication-year-count").textContent =
        n + (n === 1 ? " paper" : " papers");
      if (filtered) {
        // Automatically reveal older years that contain matching results.
        if (matches > 0) details.open = true;
      } else if (settings.beforeFilter !== null) {
        details.open = settings.beforeFilter.get(details.dataset.publicationYear)
          ?? defaultOpen(details.dataset.publicationYear);
      }
    }
    if (!filtered) settings.beforeFilter = null;
  }

  window.PublicationYears = { group, updateVisibility };
})();
