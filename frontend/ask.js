/* StageWise ask + speech helpers.
   Answers are built ONLY from the briefing and change data the engine returned.
   There is no model here: a question is matched to a topic, and the answer
   repeats what code already decided, with the items it came from.
   Works in the browser (window.StageWiseAsk) and in Node tests (module.exports). */
(function (root) {
  "use strict";

  const TOPICS = [
    ["changed", /\b(chang\w*|new|differ\w*|latest|update\w*|since|yesterday)\b/],
    ["source", /\b(source|proof|official|where|cite|citation|line|order says|evidence)\b/],
    ["school", /\b(school|class|classes|kid|kids|child|children|student)\b/],
    ["car", /\b(car|cars|drive|driving|vehicle|suv|diesel|petrol)\b/],
    ["work", /\b(work|office|wfh|job|home)\b/],
    ["outdoor", /\b(outdoor|outside|play|exercise|walk|run|mask|park)\b/],
    ["summary", /\b(tomorrow|summar\w*|explain|know|mean|briefing|overall|today|what should)\b/],
  ];

  const items = (b, topic) => {
    const s = (b.sections || []).find((x) => x.topic === topic);
    return s ? s.items.map((it, i) => ({ it, id: `item-${topic}-${i}` })) : [];
  };
  const line = (it) => `${it.who}: ${it.headline}`;

  function detect(question, briefing) {
    const q = String(question || "").toLowerCase();
    for (const s of briefing.sections || []) {
      for (let i = 0; i < s.items.length; i++) {
        const who = String(s.items[i].who || "").toLowerCase();
        if (who && who.length > 2 && q.includes(who.split(" ")[0])) return { topic: s.topic, only: i };
      }
    }
    for (const [topic, re] of TOPICS) if (re.test(q)) return { topic };
    return { topic: "unknown" };
  }

  function answer(question, briefing, changes) {
    const { topic, only } = detect(question, briefing);
    const stage = briefing.grap && briefing.grap.stage;
    const day = briefing.target_label;

    if (topic === "school" || topic === "car" || topic === "work") {
      let list = items(briefing, topic);
      if (only !== undefined) list = list.filter((x) => x.id === `item-${topic}-${only}`);
      if (!list.length) {
        const what = { school: "school-going children", car: "a car", work: "a job" }[topic];
        return { topic, text: `This family profile has no ${what}, so there's nothing to check.`, targets: [] };
      }
      return { topic, text: list.map((x) => line(x.it)).join(" "), targets: list.map((x) => x.id) };
    }

    if (topic === "changed") {
      if (!changes) return { topic, text: "I couldn't load the comparison with the previous day.", targets: [] };
      if (!changes.changed.length) {
        return { topic, text: `Nothing changes for this family between ${changes.before.label} and ${changes.after.label}. No order issued in between affects them.`, targets: [] };
      }
      const parts = changes.changed.map((c) => `${c.who}: ${c.before.tag || "nothing"} becomes ${c.after.tag}.`);
      const orders = [...new Set(changes.changed.flatMap((c) => c.caused_by.map((o) => o.doc_id)))];
      return { topic, text: `Since ${changes.before.label}: ${parts.join(" ")} Caused by ${orders.length === 1 ? "order" : "orders"} ${orders.join(", ")}.`, targets: ["changes"] };
    }

    if (topic === "source") {
      const s = briefing.grap && briefing.grap.since;
      if (!s) return { topic, text: "No CAQM order puts a GRAP stage in force for this day, so there's no order to show.", targets: [] };
      return { topic, text: `The stage comes from CAQM order ${s.doc_id}, page ${s.page}. Every answer has its own "See the line" button with the exact words.`, targets: ["since"] };
    }

    if (topic === "outdoor") {
      const adv = (briefing.also_in_force || []).map((a) => a.summary);
      const outdoorSchool = items(briefing, "school").filter((x) => /outdoor/i.test(x.it.tag + x.it.headline));
      const official = adv.concat(outdoorSchool.map((x) => line(x.it)));
      if (!official.length) {
        return { topic, text: `None of the rules in force for ${day} says anything about outdoor activities. That isn't an official all-clear either; check the order.`, targets: [] };
      }
      return { topic, text: `What the official rules in force say: ${official.join(" ")}`, targets: outdoorSchool.map((x) => x.id) };
    }

    if (topic === "summary") {
      const all = (briefing.sections || []).flatMap((s) => items(briefing, s.topic));
      const intro = stage ? `For ${day} in ${briefing.area}, GRAP Stage ${stage} is in force.` : `For ${day} in ${briefing.area}, no GRAP stage is in force.`;
      return { topic, text: `${intro} ${briefing.headline} ${all.map((x) => `${x.it.who}: ${x.it.tag}.`).join(" ")}`, targets: all.map((x) => x.id) };
    }

    return {
      topic: "unknown",
      text: "I can answer about school, the car, work, outdoor activities, what changed, or where the official source is. Try one of the suggestions.",
      targets: [],
    };
  }

  /* Speech: browser text-to-speech with a hard stop. `synth` and `Utterance` are
     injected so tests can use fakes; in the browser they are speechSynthesis and
     SpeechSynthesisUtterance. */
  function createSpeaker(synth, Utterance) {
    const available = !!(synth && Utterance);
    let speaking = false;
    let onEndCb = null;
    let token = 0;

    function finish(interrupted) {
      if (!speaking) return;
      speaking = false;
      const cb = onEndCb;
      onEndCb = null;
      if (cb) cb({ interrupted });
    }

    return {
      available,
      get speaking() { return speaking; },
      speak(chunks, { onChunk, onEnd, lang = "en-IN" } = {}) {
        if (!available) { if (onEnd) onEnd({ interrupted: false, unavailable: true }); return false; }
        this.stop();
        const my = ++token;
        speaking = true;
        onEndCb = onEnd || null;
        chunks.forEach((text, i) => {
          const u = new Utterance(text);
          u.lang = lang;
          u.rate = 1;
          u.onstart = () => { if (my === token && onChunk) onChunk(i); };
          u.onend = () => { if (my === token && i === chunks.length - 1) finish(false); };
          u.onerror = () => { if (my === token) finish(true); };
          synth.speak(u);
        });
        return true;
      },
      stop() {
        token++;
        if (available) synth.cancel();
        finish(true);
      },
    };
  }

  /* Speech-to-text, where the browser has it (Chrome, Edge). Returns null otherwise,
     and the page falls back to typing. */
  function createListener(Recognition) {
    if (!Recognition) return null;
    return {
      listen({ onText, onError, onEnd, lang = "en-IN" }) {
        const r = new Recognition();
        r.lang = lang;
        r.interimResults = false;
        r.maxAlternatives = 1;
        r.onresult = (e) => onText && onText(e.results[0][0].transcript);
        r.onerror = (e) => onError && onError(e.error || "error");
        r.onend = () => onEnd && onEnd();
        r.start();
        return r;
      },
    };
  }

  /* Sharing: the person sees every line and chooses which ones leave the page. */
  const ROMAN = ["", "I", "II", "III", "IV"];
  function shareLines(b) {
    const out = [];
    (b.sections || []).forEach((s) => s.items.forEach((it, i) => {
      const c = (it.citations || []).find((x) => x.kind === "schedule");
      out.push({ id: `item-${s.topic}-${i}`, text: `${it.who}: ${it.tag}. ${it.headline}${c ? ` (GRAP Stage ${ROMAN[c.stage]}, clause ${c.clause})` : ""}` });
    }));
    return out;
  }
  function buildShare(b, selectedIds, url) {
    const keep = new Set(selectedIds);
    const lines = shareLines(b).filter((l) => keep.has(l.id)).map((l) => l.text);
    const head = [`StageWise: ${b.target_label}, ${b.area}`,
      b.grap && b.grap.stage ? `GRAP Stage ${ROMAN[b.grap.stage]} is in force.` : "No GRAP stage is in force."];
    if (b.mode === "simulated") head.push("(Sample data from a test document, not a real order.)");
    return [...head, "", ...lines, "", `Check the official order. Details: ${url}`].join("\n");
  }

  const api = { detect, answer, createSpeaker, createListener, shareLines, buildShare };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.StageWiseAsk = api;
})(typeof window !== "undefined" ? window : globalThis);
