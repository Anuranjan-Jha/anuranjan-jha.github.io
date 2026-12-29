/* Fixtures only. No network requests or live data changes. */
"use strict";
const assert = require("node:assert/strict");
const { reconcile, sameAward } = require("../assets/award-cards.js");
const record = (id, title, date, source = "IIT Mandi faculty news") =>
  ({ id, title, date, category: "Award", source, source_url: "https://example.invalid/" });

const curated = [
  record("old", "Best Poster Award — IEEE ANTS-24", "2024-12-17"),
  record("grant", "IEEE Communications Society Travel Grant — IEEE ANTS 2024", "2024-12-10"),
  record("recognition", "Sanchar Mitra Certificate of Recognition · Department of Telecommunications", "2025-05")
];
const records = [
  record("old", "Best Poster Award — IEEE ANTS-24", "2024-12-17"),
  record("alias", "Best Poster Presentation Award at IEEE ANTS 2024", "2024"),
  record("generic", "Best Poster Award", "2024", "InfoComm Lab awards"),
  record("grant2", "IEEE ComSoc Travel Grant — ANTS-24", "2024"),
  record("rec2", "Sanchar Mitra Recognition", "2025", "InfoComm Lab awards"),
  record("new", "Best Paper Award — IEEE PIMRC 2027", "2027-09-03"),
  record("new2", "Best Paper Award at IEEE PIMRC-27", "2027", "InfoComm Lab awards"),
  record("student", "Best Student Paper Award — IEEE PIMRC 2027", "2027-09-03"),
  record("another", "Best Paper Award — IEEE SPCOM 2027", "2027-07-17"),
  record("ambiguous", "Best Paper Award", "2027", "InfoComm Lab awards"),
  record("newYear", "Best Poster Award — IEEE ANTS 2027", "2027-12-17"),
  record("sameGenericA", "Research Excellence Award", "2027-02-05"),
  record("sameGenericB", "Research Excellence Award", "2027-11-03"),
  record("sameGenericYear", "Research Excellence Award", "2027", "InfoComm Lab awards")
];
const result = reconcile(curated, records);
assert.equal(result.length, 9); // three curated and six distinct automatic awards
assert.equal(result.filter(x => x.curatedIndex !== null).length, 3);
assert.equal(result.filter(x => x.record && x.record.title.includes("Best Paper Award") && x.date.slice(0, 4) === "2027").length, 2);
assert.ok(result.find(x => x.curatedIndex === 0).members.some(x => x.id === "alias"));
assert.ok(result.find(x => x.curatedIndex === 0).members.some(x => x.id === "generic"));
assert.ok(result.find(x => x.curatedIndex === 1).members.some(x => x.id === "grant2"));
assert.ok(result.find(x => x.curatedIndex === 2).members.some(x => x.id === "rec2"));
assert.equal(result.filter(x => x.record?.title === "Research Excellence Award").length, 2);
assert.ok(!sameAward(records[5], records[7]));
assert.ok(!sameAward(records[5], records[8]));
assert.ok(!sameAward(curated[0], records[10]));
assert.deepEqual(reconcile(curated, records), reconcile(curated, records));
assert.deepEqual(result.map(x => x.date), result.map(x => x.date).sort().reverse());
console.log("Award checks passed: future verified awards, stable IDs and aliases, distinct awards/venues/years, ambiguity and reverse chronology.");
