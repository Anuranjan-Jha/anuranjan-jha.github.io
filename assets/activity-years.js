/* Research news and talk archives; always-visible awards.
   Edit this file to change browser behavior or activity-years.css for styling.
   The static award and talk layouts are mirrored in static_activity_years() in
   scripts/build_site_extras.py. Public metadata and NEW-tag logic are separate. */
(() => {
  "use strict";
  const states = new WeakMap();
  const config = {
    awards: { tag: "div", cls: "awards-grid", one: "award", many: "awards" },
    talks: { tag: "ul", cls: "timeline news-list", one: "activity", many: "activities" },
    news: { tag: "ul", cls: "recent-research", one: "update", many: "updates" }
  };

  function currentYearIST() {
    return Number(new Intl.DateTimeFormat("en-IN", {
      year: "numeric", timeZone: "Asia/Kolkata"
    }).format(new Date()));
  }

  function isRecent(date) {
    const year = Number(String(date).slice(0, 4));
    const now = currentYearIST();
    return year >= now - 1 && year <= now;
  }

  function createSection(year, type) {
    const details = document.createElement("details");
    details.className = "activity-year-group";
    details.dataset.activityYear = year;
    const summary = document.createElement("summary");
    const title = document.createElement("span");
    title.className = "activity-year-title";
    title.textContent = year;
    const count = document.createElement("span");
    count.className = "activity-year-count";
    summary.append(title, count);
    const body = document.createElement(config[type].tag);
    body.className = config[type].cls;
    details.append(summary, body);
    details.open = type !== "news" && isRecent(year);
    return details;
  }

  function groups(root) {
    return [...root.children].filter(node => node.matches("details.activity-year-group"));
  }

  function partition(cards) {
    const result = new Map();
    for (const card of cards) {
      const year = String(card.dataset.newsDate || "").slice(0, 4);
      if (!/^[0-9]{4}$/.test(year)) continue;
      if (!result.has(year)) result.set(year, []);
      result.get(year).push(card);
    }
    return result;
  }

  function countLabel(details, n, type) {
    details.querySelector(".activity-year-count").textContent =
      n + " " + (n === 1 ? config[type].one : config[type].many);
  }

  // Cards remain original DOM nodes, preserving content, badges and event handlers.
  function groupCards(root, cards, type) {
    if (!root) return;
    // Awards stay visible across all years, including records added by the live sync.
    if (type === "awards") {
      const grid = document.createElement("div");
      grid.className = "awards-grid";
      grid.append(...[...cards].sort((a, b) =>
        String(b.dataset.newsDate || "").localeCompare(String(a.dataset.newsDate || ""))));
      root.replaceChildren(grid);
      return;
    }
    let settings = states.get(root);
    const calendarYear = currentYearIST();
    const resetDefaults = !settings || settings.calendarYear !== calendarYear;
    if (resetDefaults) {
      settings = { calendarYear };
      states.set(root, settings);
    }
    const existing = new Map(groups(root).map(g => [g.dataset.activityYear, g]));
    const byYear = partition(cards);
    const sections = [];
    for (const year of [...byYear.keys()].sort((a, b) => Number(b) - Number(a))) {
      const details = existing.get(year) || createSection(year, type);
      if (resetDefaults) details.open = isRecent(year);
      const body = details.querySelector(type === "awards" ? ".awards-grid" : ".news-list");
      body.replaceChildren(...byYear.get(year));
      countLabel(details, byYear.get(year).length, type);
      sections.push(details);
    }
    root.replaceChildren(...sections);
  }

  // The news archive is OUTSIDE the scrolling list, so it is never cloned.
  function groupNews(root, cards, filtered) {
    if (!root) return;
    if (!states.has(root)) states.set(root, { beforeFilter: null, open: new Map(), filtered: false });
    const settings = states.get(root);
    const existing = new Map(groups(root).map(g => [g.dataset.activityYear, g]));
    if (!settings.filtered) {
      for (const [year, details] of existing) settings.open.set(year, details.open);
    }
    if (filtered && !settings.filtered) settings.beforeFilter = new Map(settings.open);
    const byYear = partition(cards);
    const sections = [];
    for (const year of [...byYear.keys()].sort((a, b) => Number(b) - Number(a))) {
      const details = existing.get(year) || createSection(year, "news");
      details.querySelector(".recent-research").replaceChildren(...byYear.get(year));
      countLabel(details, byYear.get(year).length, "news");
      // A category filter reveals its matching older items; clearing restores manual choices.
      details.open = filtered ? true :
        ((settings.beforeFilter || settings.open).get(year) ?? false);
      sections.push(details);
    }
    if (!filtered && settings.beforeFilter) {
      settings.open = settings.beforeFilter;
      settings.beforeFilter = null;
    }
    settings.filtered = filtered;
    root.replaceChildren(...sections);
    root.hidden = sections.length === 0;
  }

  function initialize() {
    const awards = document.getElementById("award-years");
    const talks = document.getElementById("talk-years");
    if (awards) groupCards(awards, [...awards.querySelectorAll("article.award[data-news-date]")], "awards");
    if (talks) groupCards(talks, [...talks.querySelectorAll("li[data-news-date]")], "talks");
  }

  window.ActivityYears = { isRecent, groupCards, groupNews, initialize };
})();
