/* Verified award-card reconciliation. This module only controls the Awards & Recognition
   display. It does not change the public news feed, source allowlist or synchronization.
   Run: node scripts/test_award_cards.js */
(() => {
  "use strict";

  // Conservative, explicitly known alternate spellings of the same event.
  const venues = "ants|pimrc|spcom|eucnc|wtsa|imc|globecom|wcnc|icc|ncc";
  const venuePattern = new RegExp("\\b(?:" + venues + ")\\b");

  function titleKey(title, date) {
    let text = String(title || "").normalize("NFKC").toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    const year = String(date || "").slice(0, 4);
    text = text
      .replace(/\bieee communications society(?: comsoc)?\b/g, "ieee comsoc")
      .replace(/\bcom soc\b/g, "comsoc")
      .replace(/\bbest poster presentation award\b/g, "best poster award")
      .replace(/\bcertificate of recognition\b/g, "recognition")
      .replace(/\bb e gold medal\b/g, "be gold medal")
      .replace(/\binternational conference on advanced networks and telecommunications systems(?: ants)?\b/g, "ants")
      .replace(/\binternational symposium on personal indoor and mobile radio communications(?: pimrc)?\b/g, "pimrc")
      .replace(/\binternational conference on signal processing and communications(?: spcom)?\b/g, "spcom")
      .replace(/\bworld telecommunication standardization assembly(?: wtsa)?\b/g, "wtsa")
      .replace(/\bindia mobile congress(?: imc)?\b/g, "imc");
    // A venue's "2026" and "'26" forms are equivalent for the dated award.
    if (/^\d{4}$/.test(year)) {
      text = text.replace(new RegExp("\\b(" + venues + ")\\s+(?:" + year + "|" + year.slice(2) + ")\\b", "g"), "$1");
    }
    text = text
      .replace(new RegExp("\\b(?:at|during|for attending|to attend|for)\\s+(?:the\\s+)?(?=(?:ieee\\s+)?(?:" + venues + ")\\b)", "g"), "")
      .replace(new RegExp("\\bieee\\s+(?=(?:" + venues + ")\\b)", "g"), "")
      .replace(/\s+/g, " ").trim();
    // The named DoT scheme is specific; never merge generic recognition awards.
    if (/^sanchar mitra recognition(?: department of telecommunications(?: dot)?(?: government of india)?(?: himachal pradesh lsa| hp lsa)?)?$/.test(text)) {
      return "sanchar mitra recognition";
    }
    return text;
  }

  function sameAward(a, b) {
    if (a.id && b.id && a.id === b.id) return true;
    if (a.date.slice(0, 4) !== b.date.slice(0, 4)) return false;
    const key = titleKey(a.title, a.date);
    if (!key || key !== titleKey(b.title, b.date)) return false;
    // A named conference and award together identify the recognition at that event.
    // Without that identifier, only compatible dates are merged.
    return a.date === b.date || a.date.startsWith(b.date + "-") ||
      b.date.startsWith(a.date + "-") || venuePattern.test(key);
  }

  function sameRecognitionWithoutVenue(a, b) {
    const x = titleKey(a.title, a.date), y = titleKey(b.title, b.date);
    if (a.date.slice(0, 4) !== b.date.slice(0, 4) || x === y) return false;
    if (!(a.date === b.date || a.date.startsWith(b.date + "-") || b.date.startsWith(a.date + "-"))) return false;
    const suffix = new RegExp("\\s+(?:" + venues + ")$");
    // Only one title may omit the venue. Never equate two different named events.
    const xNamed = venuePattern.test(x), yNamed = venuePattern.test(y);
    if (xNamed === yNamed) return false;
    const generic = xNamed ? b : a, specific = xNamed ? a : b;
    if (generic.date.length > specific.date.length) {
      // More precise generic evidence can match only a same-day named record.
      return false;
    }
    return xNamed ? x.replace(suffix, "") === y : y.replace(suffix, "") === x;
  }

  function sourceRank(record) {
    if (record.source === "InfoComm Lab awards") return 4;
    if (/^(?:IIT Mandi|InfoComm Lab)/.test(record.source || "")) return 3;
    if (record.source === "Academic profile") return 2;
    return 1;
  }

  function prefer(a, b) {
    return b.date.length - a.date.length || sourceRank(b) - sourceRank(a) ||
      b.date.localeCompare(a.date) || b.title.length - a.title.length ||
      String(a.id || "").localeCompare(String(b.id || ""));
  }

  function reconcile(curated, verified) {
    // Original authored cards have priority: retain their prose, links and identities.
    const groups = curated.map((record, index) => ({
      curatedIndex: index, members: [record], record: null, date: record.date
    }));

    // Most precise evidence first. Generic year-only references cannot create an
    // additional card when they match several distinct, better dated awards.
    for (const row of [...verified].sort(prefer)) {
      const exact = groups.filter(g => g.members.some(m => row.id && m.id === row.id));
      const strong = exact.length ? exact : groups.filter(g =>
        g.members.some(m => sameAward({ ...m, date: g.date }, row)));
      const matches = strong.length ? strong : groups.filter(g => {
        // Once a group has a specific named event, its generic aliases must not
        // bridge to a different venue. Prefer the named evidence for weak matching.
        const named = g.members.filter(m => venuePattern.test(titleKey(m.title, m.date)));
        const candidates = named.length ? named : g.members;
        return candidates.some(m => sameRecognitionWithoutVenue({ ...m, date: g.date }, row));
      });
      if (matches.length > 1) continue;
      if (matches.length === 1) {
        const g = matches[0];
        g.members.push(row);
        if (!g.record || prefer(row, g.record) < 0) g.record = row;
        if (row.date.startsWith(g.date + "-")) g.date = row.date;
      } else {
        groups.push({ curatedIndex: null, members: [row], record: row, date: row.date });
      }
    }
    return groups.sort((a, b) => b.date.localeCompare(a.date));
  }

  const api = { titleKey, sameAward, reconcile };
  if (typeof window !== "undefined") window.AcademicAwards = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
