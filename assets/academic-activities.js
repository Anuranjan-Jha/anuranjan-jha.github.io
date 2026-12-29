/* Reconcile verified talks, research presentations and academic activities.
   This is a display helper only. Source verification, RSS and news are separate.
   Run: node scripts/test_academic_activities.js */
(() => {
  "use strict";

  function normalize(text) {
    return String(text || "").normalize("NFKC").toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, " ").trim()
      .replace(/\b1st\b/g, "first").replace(/\b2nd\b/g, "second")
      .replace(/\b3rd\b/g, "third").replace(/\b4th\b/g, "fourth")
      .replace(/\bopen doctoral seminar\b/g, "doctoral open seminar")
      .replace(/\bph d open seminar\b/g, "doctoral open seminar")
      .replace(/\bat iit mandi\b/g, "iit mandi")
      .replace(/\s+/g, " ");
  }

  // Restrict venue aliases to identifiable events, not broad topic similarity.
  function venueKey(label, date) {
    let text = normalize(label)
      .replace(/^the\s+/, "").replace(/^ieee\s+/, "")
      .replace(/\binternational conference on advanced networks and telecommunications systems(?: ants)?\b/g, "ants")
      .replace(/\binternational symposium on personal indoor and mobile radio communications(?: pimrc)?\b/g, "pimrc")
      .replace(/\binternational conference on signal processing and communications(?: spcom)?\b/g, "spcom")
      .replace(/\bworld telecommunication standardization assembly(?: wtsa)?\b/g, "wtsa")
      .replace(/\bindia mobile congress(?: imc)?\b/g, "imc")
      .replace(/\b(?:joint )?european conference on networks and communications(?: and)?(?: 6g summit)?\b/g, "eucnc")
      .replace(/\beucnc(?: and)?(?: 6g summit)?\b/g, "eucnc");
    const year = date.slice(0, 4);
    if (/^\d{4}$/.test(year)) {
      text = text.replace(new RegExp("\\s+(?:" + year + "|" + year.slice(2) + ")$"), "");
    }
    if (/^(?:ants|pimrc|spcom|wtsa|imc|eucnc|globecom|wcnc|icc|ncc)$/.test(text)) return text;
    // Unknown events can match only an exact normalized, sufficiently specific name.
    // Keep the organizer and all other words; never infer a new conference alias.
    let labelKey = normalize(label).replace(/^the\s+/, "");
    if (/^\d{4}$/.test(year)) labelKey = labelKey.replace(new RegExp("\\s+" + year + "$"), "");
    return labelKey.length >= 12 && /\b(?:conference|workshop|symposium|congress|summit|forum|assembly)\b/.test(labelKey) ?
      "event:" + labelKey : "";
  }

  function eventInfo(record) {
    const match = String(record.title || "").match(
      /^(research presentation|conference presentation|paper presentation|presentation|research poster|poster presentation|oral presentation|conference participation|conference attendance|workshop participation|workshop attendance|participation|invited talk|keynote(?: talk)?|seminar|lecture|tutorial|panel discussion)\s*[—–:-]\s*(.+)$/i
    );
    if (!match) return null;
    const roleLabel = match[1].toLowerCase();
    const venue = venueKey(match[2], record.date);
    if (!venue) return null; // Specific talk titles and unknown venues use exact-title/date matching.
    let role = roleLabel;
    if (/^(?:conference participation|conference attendance|workshop participation|workshop attendance|participation)$/.test(roleLabel)) role = "attendance";
    else if (/^(?:research presentation|conference presentation|paper presentation|presentation)$/.test(roleLabel)) role = "presentation";
    else if (/^(?:research poster|poster presentation)$/.test(roleLabel)) role = "poster";
    if (roleLabel === "keynote talk") role = "keynote";
    return { venue, role };
  }

  function specificity(record) {
    const info = eventInfo(record);
    if (!info) return 4;
    if (info.role === "attendance") return 1;
    if (info.role === "presentation") return 2;
    return 3;
  }

  function compatibleDates(a, b) {
    return a === b || a.startsWith(b + "-") || b.startsWith(a + "-");
  }

  function sameActivity(a, b) {
    if (a.id && b.id && a.id === b.id) return true;
    if (a.date.slice(0, 4) !== b.date.slice(0, 4)) return false;
    const title = normalize(a.title);
    if (title && title === normalize(b.title) && compatibleDates(a.date, b.date)) return true;
    const x = eventInfo(a), y = eventInfo(b);
    if (!x || !y || x.venue !== y.venue) return false;
    // Event-level records can be reported on different days of the same edition.
    // Do not assume two events separated by different known months are identical.
    if (!compatibleDates(a.date, b.date) &&
      (x.venue.startsWith("event:") || a.date.slice(0, 7) !== b.date.slice(0, 7))) return false;
    if (x.role === y.role || x.role === "attendance" || y.role === "attendance") return true;
    // A generic presentation can refer to a documented poster or oral presentation;
    // distinct specific roles (including keynote, lecture, poster, oral) stay separate.
    const presentation = new Set(["presentation", "poster", "oral presentation"]);
    return presentation.has(x.role) && presentation.has(y.role) &&
      (x.role === "presentation" || y.role === "presentation");
  }

  function sourceRank(record) {
    if (/^(?:IIT Mandi|InfoComm Lab)/.test(record.source || "")) return 3;
    if (/Academic profile/i.test(record.source || "")) return 2;
    return 1;
  }

  function prefer(a, b) {
    // Prefer the actual talk/presentation over generic conference attendance.
    return specificity(b) - specificity(a) || b.date.length - a.date.length ||
      sourceRank(b) - sourceRank(a) || b.date.localeCompare(a.date) ||
      b.title.length - a.title.length || String(a.id || "").localeCompare(String(b.id || ""));
  }

  function reconcile(curated, verified) {
    const groups = curated.map((record, index) => ({
      curatedIndex: index, members: [record], record: null, date: record.date
    }));
    for (const row of [...verified].sort(prefer)) {
      const exact = groups.filter(g => g.members.some(m => row.id && m.id === row.id));
      const matches = exact.length ? exact : groups.filter(g => {
        // A generic conference listing must never bridge two distinct specific talks.
        const rank = Math.max(...g.members.map(specificity));
        return g.members.filter(m => specificity(m) === rank)
          .some(m => sameActivity({ ...m, date: g.date }, row));
      });
      // A broad listing that could refer to multiple known activities is not an
      // additional separately documented activity.
      if (matches.length > 1) continue;
      if (!matches.length) {
        groups.push({ curatedIndex: null, members: [row], record: row, date: row.date });
        continue;
      }
      const group = matches[0];
      const priorRank = Math.max(...group.members.map(specificity));
      group.members.push(row);
      if (!group.record || prefer(row, group.record) < 0) {
        group.record = row;
        // Automatic cards use the date of their most informative verified record.
        // Authored cards retain their original date unless a compatible date refines it.
        if (group.curatedIndex === null) group.date = row.date;
      }
      if (specificity(row) >= priorRank && row.date.startsWith(group.date + "-")) {
        group.date = row.date;
      }
    }
    return groups.sort((a, b) => b.date.localeCompare(a.date));
  }

  const api = { normalize, venueKey, sameActivity, reconcile };
  if (typeof window !== "undefined") window.AcademicActivities = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
