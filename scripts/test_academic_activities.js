/* Synthetic fixtures only. No network requests or live activity changes. */
"use strict";
const assert=require("node:assert/strict");
const {sameActivity,reconcile}=require("../assets/academic-activities.js");
const r=(id,title,date,category="Conference",source="IIT Mandi faculty news")=>
  ({id,title,date,category,source,source_url:"https://example.invalid/"});
const curated=[
  r("old","Research presentation — IEEE SPCOM 2026","2026-07-17"),
  r("seminar","Second doctoral open seminar · IIT Mandi","2026-04","Talk")
];
const verified=[
  r("old","Research presentation — IEEE SPCOM 2026","2026-07-17"),
  r("alias","Paper presentation — International Conference on Signal Processing and Communications (SPCOM-26)","2026-07"),
  r("attendance","Conference participation — IEEE SPCOM-26","2026-07-18"),
  r("seminaralias","2nd Ph.D. Open Seminar at IIT Mandi","2026-04-28","Talk"),
  r("poster","Research poster — IEEE PIMRC 2027","2027-09-03"),
  r("poster2","Poster presentation — IEEE PIMRC-27","2027-09"),
  r("oral","Oral presentation — IEEE PIMRC 2027","2027-09-03"),
  r("generic","Research presentation — IEEE PIMRC 2027","2027-09"),
  r("attend2","Conference participation — PIMRC-27","2027-09"),
  r("keynote1","Keynote — Signal detection for low-power IoT · IEEE PIMRC 2027","2027-09-03","Talk"),
  r("keynote2","Keynote — Optimization of RIS channels · IEEE PIMRC 2027","2027-09-03","Talk"),
  r("one","First doctoral open seminar · IIT Mandi","2027-02-25","Talk"),
  r("two","Second doctoral open seminar · IIT Mandi","2027-11","Talk"),
  r("other","Conference participation — India Mobile Congress 2027","2027-10"),
  r("other2","Conference attendance — IMC-27","2027-10-08"),
  r("newEdition","Research presentation — IEEE SPCOM 2027","2027-07-17"),
  r("unknown","Workshop participation — 5G Use Case Labs Workshop 2027","2027-01"),
  r("unknown2","Conference attendance — 5G Use Case Labs Workshop","2027-01-15"),
  r("semA","Invited lecture — Signal detection","2027-02-01","Talk"),
  r("semB","Invited lecture — Signal detection","2027-12-01","Talk"),
  r("semBroad","Invited lecture — Signal detection","2027","Talk")
];
const groups=reconcile(curated,verified);
assert.equal(groups.length,13); // two authored, eleven distinct automatic activities
assert.ok(groups.find(g=>g.curatedIndex===0).members.some(x=>x.id==="alias"));
assert.ok(groups.find(g=>g.curatedIndex===0).members.some(x=>x.id==="attendance"));
assert.equal(groups.find(g=>g.curatedIndex===1).date,"2026-04-28");
assert.ok(groups.find(g=>g.curatedIndex===1).members.some(x=>x.id==="seminaralias"));
assert.equal(groups.filter(g=>g.record?.title.includes("PIMRC")).length,4);
assert.equal(groups.filter(g=>g.record?.title==="Invited lecture — Signal detection").length,2);
assert.ok(!sameActivity(verified[4],verified[6]));
assert.ok(!sameActivity(verified[9],verified[10]));
assert.ok(!sameActivity(verified[11],verified[12]));
assert.ok(!sameActivity(curated[0],verified[15]));
assert.deepEqual(groups.map(g=>g.date),groups.map(g=>g.date).sort().reverse());
assert.deepEqual(reconcile(curated,verified),groups);
console.log("Activity matching checks passed: source duplicates, attendance, aliases, specific roles and titles, date precision, event editions and chronological order.");
