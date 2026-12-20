// Run with: node --test tests/js
// Uses the real sample data the web app ships with.
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");

const ask = require(path.join(__dirname, "..", "..", "frontend", "ask.js"));
const sample = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "..", "frontend", "sample-data.json"), "utf8"));
const b19 = sample.briefings.priya["2026-12-19"];
const c19 = sample.changes.priya["2026-12-19"];
const b18 = sample.briefings.priya["2026-12-18"];

test("car question repeats what code decided, with its item", () => {
  const a = ask.answer("Can I drive tomorrow?", b19, c19);
  assert.equal(a.topic, "car");
  assert.match(a.text, /Don't drive the diesel SUV/);
  assert.deepEqual(a.targets, ["item-car-0"]);
});

test("a child's name narrows the school answer to that child", () => {
  const a = ask.answer("what about Diya", b19, c19);
  assert.equal(a.topic, "school");
  assert.deepEqual(a.targets, ["item-school-1"]);
  assert.match(a.text, /No GRAP change for Class VII/);
});

test("work answer keeps 'not confirmed' wording", () => {
  const a = ask.answer("do I work from home?", b19, c19);
  assert.match(a.text, /not confirmed/i);
});

test("changes cite the order that caused them", () => {
  const a = ask.answer("Has anything changed in the latest order?", b19, c19);
  assert.equal(a.topic, "changed");
  assert.match(a.text, /sample-order-stage-3/);
  assert.match(a.text, /As usual becomes Hybrid/);
});

test("outdoor question never invents advice", () => {
  const a = ask.answer("is it ok to play outdoors?", b18, sample.changes.priya["2026-12-18"]);
  assert.match(a.text, /isn't an official all-clear/);
});

test("source with no stage in force says so", () => {
  const a = ask.answer("show me the official source", b18, null);
  assert.match(a.text, /no order to show/);
});

test("unknown question offers what it can answer", () => {
  assert.equal(ask.answer("what's the cricket score", b19, c19).topic, "unknown");
});

test("speech can be interrupted mid-briefing", () => {
  const spoken = [];
  let cancelled = 0;
  const synth = { speak: (u) => spoken.push(u), cancel: () => { cancelled++; } };
  function Utt(text) { this.text = text; }
  const sp = ask.createSpeaker(synth, Utt);
  let ended = null;
  sp.speak(["one", "two", "three"], { onEnd: (e) => { ended = e; } });
  assert.equal(sp.speaking, true);
  spoken[0].onstart();
  sp.stop();
  assert.equal(sp.speaking, false);
  assert.equal(cancelled >= 1, true);
  assert.deepEqual(ended, { interrupted: true });
  spoken[2].onend(); // a late event from the cancelled run must not restart anything
  assert.equal(sp.speaking, false);
});

test("speech finishing normally reports not interrupted", () => {
  const spoken = [];
  const sp = ask.createSpeaker({ speak: (u) => spoken.push(u), cancel() {} }, function (t) { this.text = t; });
  let ended = null;
  sp.speak(["a", "b"], { onEnd: (e) => { ended = e; } });
  spoken[1].onend();
  assert.deepEqual(ended, { interrupted: false });
});

test("no speech service: clear unavailable result, nothing thrown", () => {
  const sp = ask.createSpeaker(undefined, undefined);
  let ended = null;
  assert.equal(sp.available, false);
  assert.equal(sp.speak(["x"], { onEnd: (e) => { ended = e; } }), false);
  assert.equal(ended.unavailable, true);
  assert.equal(ask.createListener(undefined), null);
});

test("sharing includes only the lines the person ticked", () => {
  const lines = ask.shareLines(b19);
  assert.equal(lines.length, 4);
  const text = ask.buildShare(b19, ["item-car-0"], "http://x");
  assert.match(text, /Diesel SUV: Don't drive/);
  assert.doesNotMatch(text, /Aarav|Diya|Priya:/);
  assert.match(text, /Sample data/);          // simulated data is never shared as real
  assert.match(text, /clause 5/);
});

test("sharing nothing selected still sends no family details", () => {
  const text = ask.buildShare(b19, [], "http://x");
  for (const l of ask.shareLines(b19)) assert.equal(text.includes(l.text), false);
});
