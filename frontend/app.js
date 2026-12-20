/* StageWise web app. No framework, no build step: Amplify serves these files as they are.
   Every string that came from a document or a model is escaped before it reaches the DOM. */
(() => {
  "use strict";

  const API = (window.STAGEWISE_API || "").replace(/\/$/, "");
  const ROMAN = ["", "I", "II", "III", "IV"];
  const BANDS = ["", "Poor", "Very poor", "Severe", "Severe+"];
  const TOPIC_ICON = { school: "i-school", car: "i-car", work: "i-work" };
  const LEVEL_TEXT = { act: "Changes", watch: "Not decided yet", clear: "No change" };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const icon = (id, cls = "") => `<svg class="${cls}" aria-hidden="true"><use href="#${id}"/></svg>`;

  const params = new URLSearchParams(location.search);
  const state = {
    sample: null,
    families: [],
    family: params.get("family"),
    date: params.get("date"),
    view: params.get("view") === "rules" ? "rules" : "family",
    briefing: null,
    ruleFilter: "all",
    dir: 0,
  };

  // ---------------- data ----------------
  async function loadSample() {
    if (!state.sample) {
      const r = await fetch("sample-data.json");
      if (!r.ok) throw new Error("The sample data file is missing.");
      state.sample = await r.json();
      $("#sample-banner").hidden = false;
    }
    return state.sample;
  }

  async function get(path) {
    if (!API) {
      const s = await loadSample();
      const u = new URL(path, "http://local");
      if (u.pathname === "/families") return s.families;
      const fam = u.searchParams.get("family");
      if (u.pathname === "/briefing") return (s.briefings[fam] || {})[u.searchParams.get("date") || s.default_date];
      if (u.pathname === "/changes") return (s.changes[fam] || {})[u.searchParams.get("to") || s.default_date];
      if (u.pathname === "/rules") return s.rules;
      if (u.pathname === "/state") return s.state;
    }
    let r;
    try {
      r = await fetch(API + path, { headers: { accept: "application/json" } });
    } catch {
      throw new Error("StageWise can't be reached. Check your connection.");
    }
    const body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(body.error || `The server answered ${r.status}.`);
    return body;
  }

  function syncUrl() {
    const p = new URLSearchParams();
    if (state.family) p.set("family", state.family);
    if (state.date) p.set("date", state.date);
    if (state.view !== "family") p.set("view", state.view);
    history.replaceState(null, "", `${location.pathname}${p.toString() ? "?" + p : ""}`);
  }

  // ---------------- helpers ----------------
  function todayIST() {
    return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
  }
  function addDays(iso, n) {
    const d = new Date(`${iso}T12:00:00Z`);
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }
  function relDay(iso) {
    const t = todayIST();
    if (iso === t) return "Today";
    if (iso === addDays(t, 1)) return "Tomorrow";
    if (iso === addDays(t, -1)) return "Yesterday";
    return "";
  }
  const fmtLines = (c) => (c.line_start === c.line_end ? `line ${c.line_start}` : `lines ${c.line_start}–${c.line_end}`);
  const levelIcon = (level) => icon(`i-${level}`);
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

  function familyMeta(f) {
    const parts = [f.area];
    if (f.children?.length) parts.push(plural(f.children.length, "child", "children"));
    if (f.vehicles?.length) parts.push(f.vehicles[0].label);
    return parts.join(", ");
  }

  function toast(msg, ok = false) {
    const t = $("#toast");
    t.innerHTML = `${ok ? icon("i-clear") : ""}<span>${esc(msg)}</span>`;
    t.classList.add("show");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => t.classList.remove("show"), 2200);
  }

  // Restart an entrance animation (only after something the person did).
  function replay(el, cls = "enter") {
    if (!el) return;
    el.classList.remove(cls);
    void el.offsetWidth;
    el.classList.add(cls);
  }

  // ---------------- theme ----------------
  const root = document.documentElement;
  const metaTheme = document.querySelector('meta[name="theme-color"]');
  const THEME_BG = { dark: "#1f2633", light: "#eceff3" };

  function applyTheme(t) {
    root.setAttribute("data-theme", t);
    metaTheme?.setAttribute("content", THEME_BG[t]);
    const btn = $("#theme-toggle");
    btn?.setAttribute("aria-label", t === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }

  function setTheme(t, origin) {
    try { localStorage.setItem("sw-theme", t); } catch { /* private mode */ }
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!document.startViewTransition || reduce || !origin) {
      root.classList.add("theme-anim");
      applyTheme(t);
      setTimeout(() => root.classList.remove("theme-anim"), 400);
      return;
    }
    const r = origin.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const end = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    document.startViewTransition(() => applyTheme(t)).ready.then(() => {
      root.animate({ clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${end}px at ${x}px ${y}px)`] },
        { duration: 520, easing: "cubic-bezier(.2,.7,.2,1)", pseudoElement: "::view-transition-new(root)" });
    });
  }

  applyTheme(root.getAttribute("data-theme") || "dark");
  $("#theme-toggle").onclick = (e) => setTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark", e.currentTarget);
  matchMedia("(prefers-color-scheme: light)").addEventListener?.("change", (e) => {
    let saved = null;
    try { saved = localStorage.getItem("sw-theme"); } catch { /* ignore */ }
    if (!saved) applyTheme(e.matches ? "light" : "dark");
  });

  // ---------------- pieces ----------------
  function slip(c) {
    const source = c.kind === "order"
      ? `<b>CAQM order</b><span>${esc(c.doc_id)}, page ${esc(c.page)}, ${fmtLines(c)}</span>`
      : `<b>GRAP schedule, Stage ${ROMAN[c.stage] || esc(c.stage)}, clause ${esc(c.clause)}</b><span>Page ${esc(c.page)}, ${fmtLines(c)}</span>`;
    const check = c.kind === "order" ? "" : c.status === "verified_relocated"
      ? `<span class="check warn">${icon("i-watch")}Found in the document; line numbers corrected</span>`
      : `<span class="check">${icon("i-clear")}Found word for word in the document</span>`;
    return `<figure class="slip">
      <figcaption class="slip-cap">${source}${check}</figcaption>
      <blockquote class="slip-text"><mark>${esc(c.quote)}</mark></blockquote>
    </figure>`;
  }

  function meter(stage) {
    return `<div class="meter">
      <div class="meter-label"><b>${stage ? `GRAP Stage ${ROMAN[stage]} is in force` : "No GRAP stage in force"}</b><span>Air quality band</span></div>
      <ol aria-label="GRAP stages">${[1, 2, 3, 4].map((s) => `
        <li class="${s < stage ? "on" : ""} ${s === stage ? "now" : ""}" style="--i:${s - 1}" ${s === stage ? 'aria-current="step"' : ""}>
          <span class="bar"></span><span class="band">${ROMAN[s]} ${BANDS[s]}</span>
        </li>`).join("")}
      </ol>
    </div>`;
  }

  function answerCard(b) {
    const g = b.grap;
    const rel = API ? relDay(b.target_date) : "";
    const board = b.sections.map((s, n) => `
      <li style="--i:${n}"><a class="row" href="#item-${esc(s.topic)}-0" data-jump="${esc(s.topic)}">
        <span class="topic-icon">${icon(TOPIC_ICON[s.topic] || "i-doc")}</span>
        <div><h3>${esc(s.title)}</h3><ul>${s.items.map((it, i) => `
          <li data-item="item-${esc(s.topic)}-${i}"><span class="name">${esc(it.who || it.subject)}</span>
              <span class="tag ${esc(it.level)}">${levelIcon(it.level)}${esc(it.tag || LEVEL_TEXT[it.level])}<span class="sr">, ${LEVEL_TEXT[it.level]}</span></span></li>`).join("")}
        </ul></div>
      </a></li>`).join("");

    return `<div class="answer-card">
      <div class="answer-head">
        <div class="daynav">
          <button class="iconbtn" type="button" data-day="-1" aria-label="Previous day" ${canDay(b, -1) ? "" : "disabled"}>${icon("i-left")}</button>
          <div class="day ${state.dir > 0 ? "from-right" : state.dir < 0 ? "from-left" : ""}">
            ${rel ? `<span class="rel">${rel}</span>` : ""}
            <span class="date">${esc(b.target_label)}</span>
            <span class="place">${esc(b.area)}</span>
          </div>
          <button class="iconbtn" type="button" data-day="1" aria-label="Next day" ${canDay(b, 1) ? "" : "disabled"}>${icon("i-right")}</button>
        </div>
        ${meter(g.stage)}
        <p class="headline">${esc(b.headline)}</p>
      </div>
      <ul class="board">${board}</ul>
      <div class="share">
        <button class="btn primary" type="button" id="share">${icon("i-send")}Share</button>
        <button class="btn" type="button" id="listen" aria-pressed="false">${icon("i-speaker")}<span>Listen</span></button>
        <button class="btn icon-only" type="button" id="copy" aria-label="Copy the summary">${icon("i-copy")}</button>
      </div>
    </div>
    ${g.since ? `<p class="since">${g.since.type === "revoke" ? `Stage ${ROMAN[g.since.stage]} lifted` : "Put in force"} by the CAQM order of ${esc(orderWhen(g.since))}. <button type="button" id="since-btn" aria-expanded="false" aria-controls="since-slip">See the line</button></p>
      <div class="panel" id="since-slip" inert><div class="panel-inner">${slip(g.since)}</div></div>` : `<p class="since">No CAQM order puts a GRAP stage in force for this day.</p>`}
    ${g.relaxations.map((r) => `<p class="since">A later order relaxed Stage ${ROMAN[r.stage]}, clause ${esc(r.clauses.join(", "))}${r.scope ? ` for ${esc(r.scope)}` : ""}.</p>`).join("")}`;
  }

  function orderWhen(s) {
    const d = new Date(`${s.issued_on}T${s.issued_time || "00:00"}:00+05:30`);
    const opts = { day: "numeric", month: "short", timeZone: "Asia/Kolkata" };
    if (s.issued_time) Object.assign(opts, { hour: "numeric", minute: "2-digit" });
    return d.toLocaleString("en-IN", opts);
  }

  function itemCard(it, topic, i) {
    const id = `item-${topic}-${i}`;
    const cites = it.citations || [];
    return `<article class="item ${esc(it.level)}" id="${id}">
      <div class="item-top">
        <p class="subject">${esc(it.subject)}</p>
        <span class="tag ${esc(it.level)}">${levelIcon(it.level)}${LEVEL_TEXT[it.level]}</span>
      </div>
      <h4>${esc(it.headline)}</h4>
      <p class="detail">${esc(it.detail)}</p>
      <div class="disclosures">
        ${cites.length ? `<button type="button" class="disc source" aria-expanded="false" aria-controls="${id}-src">${icon("i-right", "chev")}${cites.length > 1 ? `See the ${cites.length} lines that say so` : "See the line that says so"}</button>` : ""}
        ${it.couldnt_verify?.length ? `<button type="button" class="disc" aria-expanded="false" aria-controls="${id}-cv">${icon("i-right", "chev")}What we couldn't check</button>` : ""}
      </div>
      ${cites.length ? `<div class="panel" id="${id}-src" inert><div class="panel-inner">${cites.map(slip).join("")}</div></div>` : ""}
      ${it.couldnt_verify?.length ? `<div class="panel" id="${id}-cv" inert><div class="panel-inner"><ul>${it.couldnt_verify.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></div></div>` : ""}
    </article>`;
  }

  function details(b) {
    return `
      ${b.trust ? trustStrip(b.trust) : ""}
      <section id="changes" class="changes" aria-live="polite" style="--i:0"><div class="skel item-s"></div></section>
      <h2 class="details-title" style="--i:1">The details, with sources</h2>
      <p class="details-sub" style="--i:2">Each answer comes with the exact line of the order behind it.</p>
      ${b.sections.map((s, n) => `
        <section class="topic" style="--i:${n + 2}" aria-labelledby="h-${esc(s.topic)}">
          <h3 class="topic-head" id="h-${esc(s.topic)}">${icon(TOPIC_ICON[s.topic] || "i-doc")}${esc(s.title)}</h3>
          ${s.items.map((it, i) => itemCard(it, s.topic, i)).join("")}
        </section>`).join("")}
      ${b.also_in_force?.length ? `<section class="also"><h3>Also in force for everyone</h3><ul>${b.also_in_force.map((a) => `<li>${esc(a.summary)}</li>`).join("")}</ul></section>` : ""}`;
  }

  function shareText(b) {
    const lines = [`StageWise: ${b.target_label}, ${b.area}`, b.grap.stage ? `GRAP Stage ${ROMAN[b.grap.stage]} (${BANDS[b.grap.stage]}) is in force.` : "No GRAP stage is in force.", ""];
    for (const s of b.sections) {
      for (const it of s.items) {
        const c = (it.citations || []).find((x) => x.kind === "schedule");
        lines.push(`${it.who}: ${it.tag}. ${it.headline}${c ? ` (GRAP Stage ${ROMAN[c.stage]}, clause ${c.clause})` : ""}`);
      }
    }
    lines.push("", `Sources and details: ${location.href}`);
    return lines.join("\n");
  }

  // ---------------- views ----------------
  function renderPicker() {
    const box = $("#family-picker");
    box.innerHTML = state.families.map((f) => `
      <button type="button" class="fam" role="radio" aria-checked="${f.id === state.family}" data-id="${esc(f.id)}" tabindex="${f.id === state.family ? 0 : -1}">
        <span class="avatar" aria-hidden="true">${esc(f.id.slice(0, 1).toUpperCase())}</span>
        <span class="fam-name">${esc(f.name)}</span>
        <span class="fam-meta">${esc(familyMeta(f))}</span>
      </button>`).join("");
    box.onclick = (e) => {
      const btn = e.target.closest(".fam");
      if (btn) choose(btn.dataset.id);
    };
    box.onkeydown = (e) => {
      if (!["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) return;
      e.preventDefault();
      const ids = state.families.map((f) => f.id);
      const i = ids.indexOf(state.family);
      const next = ids[(i + (e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : ids.length - 1)) % ids.length];
      choose(next);
      $(`.fam[data-id="${next}"]`).focus();
    };
  }

  function choose(id) {
    if (id === state.family) return;
    state.family = id;
    $$(".fam").forEach((b) => {
      const on = b.dataset.id === id;
      b.setAttribute("aria-checked", String(on));
      b.tabIndex = on ? 0 : -1;
    });
    syncUrl();
    renderBriefing();
  }

  function skeleton() {
    $("#answer").innerHTML = `<div class="skel card" aria-hidden="true"></div><p class="sr">Loading your family's answer…</p>`;
    $("#details").innerHTML = `<div class="skel title"></div><div class="skel item-s"></div><div class="skel item-s"></div><div class="skel item-s"></div>`;
  }

  function errorBox(msg, retry) {
    return `<div class="error"><p>${esc(msg)}</p><button class="btn" type="button" data-retry="${retry}">Try again</button></div>`;
  }

  async function renderBriefing() {
    skeleton();
    let b;
    try {
      const q = new URLSearchParams({ family: state.family });
      if (state.date) q.set("date", state.date);
      b = await get(`/briefing?${q}`);
      if (!b) throw new Error("No answer for this family yet.");
    } catch (e) {
      $("#answer").innerHTML = errorBox(e.message, "briefing");
      $("#details").innerHTML = "";
      return;
    }
    state.briefing = b;
    if (API && !state.date) state.date = b.target_date;
    document.documentElement.style.setProperty("--stage", b.grap.stage || 0);
    speaker.stop();
    $("#answer").innerHTML = answerCard(b) + askPanel();
    $("#details").innerHTML = details(b);
    replay($("#answer"));
    replay($("#details"));
    state.dir = 0;
    wireBriefing();
    wireTrust();
    wireAsk();
    loadChanges(b);
  }


  // ---------------- consent-first sharing ----------------
  function openShare() {
    const dlg = $("#share-dlg");
    const b = state.briefing;
    const lines = Ask.shareLines(b);
    $("#share-list").innerHTML = lines.map((l) => `
      <label class="share-line"><input type="checkbox" value="${esc(l.id)}" checked><span>${esc(l.text)}</span></label>`).join("");
    const update = () => {
      const ids = $$("#share-list input:checked").map((x) => x.value);
      $("#share-preview").textContent = Ask.buildShare(b, ids, location.href);
      $("#share-go").textContent = ids.length ? `Share ${ids.length} line${ids.length === 1 ? "" : "s"}` : "Share the header only";
    };
    $("#share-list").onchange = update;
    update();
    $("#share-go").onclick = async () => {
      const text = $("#share-preview").textContent;
      dlg.close();
      if (navigator.share) {
        try { await navigator.share({ title: "StageWise", text }); } catch { /* closed */ }
      } else {
        window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener");
      }
    };
    $("#share-copy").onclick = async () => {
      try { await navigator.clipboard.writeText($("#share-preview").textContent); toast("Copied. Nothing was sent.", true); dlg.close(); }
      catch { toast("Couldn't copy. Select the text in the preview instead."); }
    };
    $("#share-cancel").onclick = () => dlg.close();
    if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
  }

  // ---------------- guided demo (?demo=1) ----------------
  const demo = { running: false, token: 0 };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function waitFor(fn, ms = 4000) {
    const t0 = Date.now();
    while (Date.now() - t0 < ms) { if (fn()) return true; await sleep(100); }
    return false;
  }

  function demoCaption(n, total, text) {
    const bar = $("#demo-bar");
    bar.hidden = false;
    $("#demo-step").textContent = `Step ${n} of ${total}`;
    $("#demo-text").textContent = text;
  }

  async function goTo(family, dateIso) {
    if (family !== state.family) {
      state.family = family;
      $$(".fam").forEach((b) => { const on = b.dataset.id === family; b.setAttribute("aria-checked", String(on)); b.tabIndex = on ? 0 : -1; });
    }
    state.date = dateIso;
    syncUrl();
    await renderBriefing();
    await waitFor(() => $("#changes .changes-title"));
  }

  async function runDemo() {
    const my = ++demo.token;
    demo.running = true;
    const alive = () => demo.running && demo.token === my;
    const pause = async (ms) => { const end = Date.now() + ms; while (Date.now() < end) { if (!alive()) throw new Error("stopped"); await sleep(100); } };
    const dates = state.sample?.dates || [addDays(todayIST(), -1), todayIST(), addDays(todayIST(), 1)];
    const steps = [
      ["Priya's family the day before the order: no GRAP stage, nothing changes.", async () => { setView("family"); await goTo("priya", dates[0]); }],
      ["9 PM: a Stage III order arrives. Three answers change for Priya's family.", async () => { state.dir = 1; await goTo("priya", dates[1]); }],
      ["Each change names the order that caused it, with the exact lines.", async () => {
        const b = $(".change .disc.source"); b?.scrollIntoView({ behavior: "smooth", block: "center" }); await pause(700); b?.click(); }],
      ["Trust Loop: code found 10 quotes, rejected 1 invented rule, and downgraded a 'required' that the text calls 'may'.", async () => {
        $(".loop .step[data-step='verify']")?.click(); $(".trust")?.scrollIntoView({ behavior: "smooth", block: "start" }); }],
      ["Listen: the briefing is read aloud, and can be stopped at any moment.", async () => {
        window.scrollTo({ top: 0, behavior: "smooth" }); await pause(600);
        if (speaker.available) { listen(); await pause(5000); if (speaker.speaking) speaker.stop(); }
        else { toast("This browser can't read aloud; the answers are on screen."); } }],
      ["Ask a question. The answer repeats what code decided, and shows its source.", async () => {
        const inp = $("#ask-input"); inp?.scrollIntoView({ behavior: "smooth", block: "center" }); await pause(600);
        inp.value = "Can I drive?"; runAsk("Can I drive?"); await pause(2500); $("#ask-show")?.click(); }],
      ["A later order relaxes the school rule. StageWise shows that too, with its source.", async () => {
        state.dir = 1; window.scrollTo({ top: 0, behavior: "smooth" }); await goTo("priya", dates[2]); }],
      ["That's StageWise: the model reads, code decides, evidence earns trust.", async () => {}],
    ];
    try {
      for (let i = 0; i < steps.length; i++) {
        if (!alive()) return;
        demoCaption(i + 1, steps.length, steps[i][0]);
        await steps[i][1]();
        await pause(i === steps.length - 1 ? 3000 : 4200);
      }
    } catch { /* stopped */ }
    stopDemo();
  }

  function stopDemo() {
    demo.running = false;
    demo.token++;
    speaker.stop();
    $("#demo-bar").hidden = true;
  }

  // ---------------- what changed ----------------
  async function loadChanges(b) {
    const box = $("#changes");
    state.changes = null;
    try {
      const q = new URLSearchParams({ family: state.family, to: b.target_date });
      state.changes = await get(`/changes?${q}`);
      if (!state.changes) throw new Error("No comparison available for this day.");
    } catch (e) {
      box.innerHTML = `<h2 class="changes-title">What changed</h2><p class="muted">Couldn't compare with the previous day: ${esc(e.message)}</p>`;
      return;
    }
    box.innerHTML = changesPanel(state.changes);
    $$(".disc", box).forEach((btn) => (btn.onclick = () => toggle(btn, document.getElementById(btn.getAttribute("aria-controls")))));
  }

  const KIND = { new: "New", eased: "Eased", modified: "Changed" };
  function changesPanel(c) {
    const head = `<h2 class="changes-title">What changed since ${esc(c.before.label)}</h2>`;
    if (!c.changed.length) {
      return `${head}<p class="muted">${c.orders_between.length
        ? "Orders were issued in between, but none of them changes anything for this family."
        : "No CAQM order was issued in between, so nothing changed for this family."}</p>`;
    }
    return `${head}
      <ul class="change-list">${c.changed.map((x, i) => {
        const why = x.caused_by[0];
        return `<li class="change">
          <div class="change-row">
            <span class="change-kind ${esc(x.kind)}">${KIND[x.kind] || "Changed"}</span>
            <span class="name">${esc(x.who)}</span>
            <span class="tag ${esc(x.before.level)} from">${esc(x.before.tag || "nothing")}</span>
            <svg class="arrow" aria-hidden="true"><use href="#i-right"/></svg>
            <span class="tag ${esc(x.after.level)}">${levelIcon(x.after.level)}${esc(x.after.tag)}</span>
          </div>
          <p class="detail">${esc(x.after.headline)}</p>
          <div class="disclosures">
            <button type="button" class="disc source" aria-expanded="false" aria-controls="chg-${i}">${icon("i-right", "chev")}Why: see the order${x.rule_citations.length ? " and the rule" : ""}</button>
          </div>
          <div class="panel" id="chg-${i}" inert><div class="panel-inner">
            ${why ? slip(why) : ""}${x.rule_citations.slice(0, 1).map(slip).join("")}
          </div></div>
        </li>`;
      }).join("")}</ul>
      ${c.unchanged.length ? `<p class="muted small-note">No change for ${esc(c.unchanged.map((u) => u.who).join(", "))}.</p>` : ""}`;
  }

  // ---------------- trust loop ----------------
  const STEP_ICON = { ok: "i-clear", warn: "i-act", sim: "i-watch" };
  const STEP_TEXT = { ok: "OK", warn: "Check", sim: "Simulated" };
  function trustStrip(t) {
    const sel = state.trustStep || "verify";
    const cur = t.steps.find((s) => s.key === sel) || t.steps[0];
    return `<section class="trust" aria-labelledby="trust-h" style="--i:0">
      <div class="trust-head">
        <h2 id="trust-h">Trust Loop</h2>
        <span class="mode ${t.mode === "bedrock" ? "live" : "sim"}">${t.mode === "bedrock" ? "Read by Amazon Bedrock" : "Simulated extraction"}</span>
      </div>
      <ol class="loop" role="tablist" aria-label="How this answer was checked">${t.steps.map((s, n) => `
        <li><button type="button" role="tab" class="step ${esc(s.status)}" data-step="${esc(s.key)}" aria-selected="${s.key === cur.key}" style="--n:${n}">
          ${icon(STEP_ICON[s.status] || "i-clear")}<span class="step-label">${esc(s.label)}</span><span class="sr">, ${STEP_TEXT[s.status] || ""}</span>
        </button></li>`).join("")}
      </ol>
      <div class="step-detail" role="tabpanel">
        <p><b>${esc(cur.label)}.</b> ${esc(cur.summary)}</p>
        ${cur.details.length ? `<ul>${cur.details.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>` : ""}
      </div>
      ${t.warnings.length ? `<ul class="warnings">${t.warnings.map((w) => `<li>${icon("i-act")}<span>${esc(w)}</span></li>`).join("")}</ul>` : ""}
    </section>`;
  }

  function wireTrust() {
    $$(".loop .step").forEach((btn) => (btn.onclick = () => {
      state.trustStep = btn.dataset.step;
      const sec = $(".trust");
      const tmp = document.createElement("div");
      tmp.innerHTML = trustStrip(state.briefing.trust);
      sec.replaceWith(tmp.firstElementChild);
      wireTrust();
      $(`.loop .step[data-step="${state.trustStep}"]`)?.focus();
    }));
  }

  // ---------------- voice: listen and ask ----------------
  const Ask = window.StageWiseAsk;
  const speaker = Ask.createSpeaker(window.speechSynthesis, window.SpeechSynthesisUtterance);
  const listener = Ask.createListener(window.SpeechRecognition || window.webkitSpeechRecognition);

  function briefingChunks(b) {
    const chunks = [];
    const ids = [];
    if (b.mode === "simulated") { chunks.push("Sample data from a test document, not a real order."); ids.push(null); }
    chunks.push(`${b.target_label}, ${b.area}. ${b.grap.stage ? `GRAP Stage ${b.grap.stage} is in force.` : "No GRAP stage is in force."}`); ids.push(null);
    chunks.push(b.headline); ids.push(null);
    b.sections.forEach((s) => s.items.forEach((it, i) => { chunks.push(`${it.who}. ${it.headline}`); ids.push(`item-${s.topic}-${i}`); }));
    return { chunks, ids };
  }

  function setSpeakingRow(id) {
    $$(".board li[data-item]").forEach((li) => li.classList.toggle("speaking", li.dataset.item === id));
  }

  function setListenButton(on) {
    const btn = $("#listen");
    if (!btn) return;
    btn.setAttribute("aria-pressed", String(on));
    btn.querySelector("span").textContent = on ? "Stop" : "Listen";
    btn.querySelector("use").setAttribute("href", on ? "#i-stop" : "#i-speaker");
  }

  function listen() {
    if (speaker.speaking) { speaker.stop(); return; }
    if (!speaker.available) { toast("This browser can't read aloud. The answers are all on screen."); return; }
    const { chunks, ids } = briefingChunks(state.briefing);
    setListenButton(true);
    speaker.speak(chunks, {
      onChunk: (i) => setSpeakingRow(ids[i]),
      onEnd: ({ interrupted }) => { setListenButton(false); setSpeakingRow(null); if (interrupted) toast("Stopped"); },
    });
  }

  const SUGGEST = ["What should we know about tomorrow?", "What changed?", "Can I drive?", "Is school on?", "Do I work from home?", "Outdoor activities?", "Show me the source"];

  function askPanel() {
    return `<section class="ask" aria-labelledby="ask-h">
      <h2 id="ask-h">Ask about this day</h2>
      <form id="ask-form" class="ask-form" autocomplete="off">
        <label class="sr" for="ask-input">Your question</label>
        <input id="ask-input" type="text" placeholder="For example: can I drive?" maxlength="200">
        ${listener ? `<button type="button" class="iconbtn" id="mic" aria-label="Ask by voice">${icon("i-mic")}</button>` : ""}
        <button type="submit" class="btn">Ask</button>
      </form>
      <div class="chips">${SUGGEST.map((q) => `<button type="button" class="chip" data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>
      <label class="speak-toggle"><input type="checkbox" id="speak-answers" ${speaker.available ? "checked" : "disabled"}> Read answers aloud${speaker.available ? "" : " (not available in this browser)"}</label>
      ${listener ? "" : `<p class="muted small-note">Voice questions need Chrome or Edge. Typing works everywhere.</p>`}
      <div id="ask-out" class="ask-out" aria-live="polite"></div>
      <p class="muted small-note">Answers repeat what code decided above. No AI writes them.</p>
    </section>`;
  }

  function runAsk(question, heard = false) {
    const q = String(question || "").trim();
    if (!q) return;
    speaker.stop();
    const a = Ask.answer(q, state.briefing, state.changes);
    const out = $("#ask-out");
    out.innerHTML = `<p class="asked">${heard ? "You said" : "You asked"}: <q>${esc(q)}</q></p>
      <p class="reply">${esc(a.text)}</p>
      ${a.targets.length ? `<button type="button" class="btn small" id="ask-show">${icon("i-doc")}Show where this comes from</button>` : ""}`;
    replay(out, "view-in");
    const show = $("#ask-show");
    if (show) show.onclick = () => showTarget(a.targets[0]);
    if ($("#speak-answers")?.checked && speaker.available) {
      speaker.speak([a.text], { onEnd: () => {} });
    }
  }

  function showTarget(id) {
    speaker.stop();
    if (id === "changes") { $("#changes")?.scrollIntoView({ behavior: "smooth", block: "start" }); return; }
    if (id === "since") { const b = $("#since-btn"); if (b && b.getAttribute("aria-expanded") !== "true") b.click(); b?.scrollIntoView({ behavior: "smooth", block: "center" }); return; }
    const el = document.getElementById(id);
    if (!el) return;
    const src = el.querySelector(".disc.source");
    if (src && src.getAttribute("aria-expanded") !== "true") src.click();
    el.scrollIntoView({ behavior: "smooth", block: "start" });
    el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
  }

  function wireAsk() {
    $("#listen").onclick = listen;
    $("#ask-form").onsubmit = (e) => { e.preventDefault(); runAsk($("#ask-input").value); };
    $$(".chip").forEach((c) => (c.onclick = () => { $("#ask-input").value = c.dataset.q; runAsk(c.dataset.q); }));
    const mic = $("#mic");
    if (mic && listener) mic.onclick = () => {
      speaker.stop();
      mic.classList.add("live");
      mic.setAttribute("aria-label", "Listening");
      listener.listen({
        onText: (t) => { $("#ask-input").value = t; runAsk(t, true); },
        onError: (err) => toast(err === "not-allowed" ? "Microphone blocked. Allow it in the browser, or type." : "Didn't catch that. Try again or type."),
        onEnd: () => { mic.classList.remove("live"); mic.setAttribute("aria-label", "Ask by voice"); },
      });
    };
  }

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (demo.running) stopDemo();
    else if (speaker.speaking) speaker.stop();
  });

  function canDay(b, dir) {
    if (API) return true;
    return !!state.sample && state.sample.dates.includes(addDays(b.target_date, dir));
  }

  function wireBriefing() {
    $$("[data-day]").forEach((btn) => (btn.onclick = () => {
      state.dir = Number(btn.dataset.day);
      state.date = addDays(state.briefing.target_date, state.dir);
      syncUrl();
      renderBriefing();
    }));
    $$("[data-jump]").forEach((a) => (a.onclick = (e) => {
      e.preventDefault();
      const target = $(`#item-${a.dataset.jump}-0`);
      if (!target) return;
      target.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
      target.classList.remove("flash");
      void target.offsetWidth;
      target.classList.add("flash");
    }));
    const sinceBtn = $("#since-btn");
    if (sinceBtn) sinceBtn.onclick = () => toggle(sinceBtn, $("#since-slip"));
    $$(".disc").forEach((btn) => (btn.onclick = () => toggle(btn, document.getElementById(btn.getAttribute("aria-controls")))));
    $("#copy").onclick = () => openShare();
    $("#share").onclick = () => openShare();
  }

  function toggle(btn, panel) {
    const open = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", String(open));
    panel.classList.toggle("open", open);
    panel.inert = !open;
  }

  // ---------------- rulebook ----------------
  const STATUS = {
    verified: ["i-clear", "ok", "Quote found word for word"],
    verified_relocated: ["i-watch", "moved", "Quote found; line numbers corrected"],
    unverified: ["i-act", "bad", "Quote not found, so this rule is never used"],
  };
  const OBLIGATION = {
    mandatory: ['<span class="pill req">Required</span>'],
    state_decides: ['<span class="pill">Left to a government</span>'],
    advisory: ['<span class="pill">Advice</span>'],
  };

  async function renderRules() {
    const box = $("#rulebook");
    box.innerHTML = `<div class="rb"><div class="skel title"></div><div class="skel item-s"></div><div class="skel item-s"></div></div>`;
    let data;
    try { data = state.rules || (state.rules = await get("/rules")); }
    catch (e) { box.innerHTML = errorBox(e.message, "rules"); return; }

    if (!data.rules?.length) {
      box.innerHTML = `<div class="rb"><h1>Rulebook</h1><p class="rb-intro">No GRAP schedule has been read yet. Upload the schedule PDF to the documents bucket under <code>schedule/</code>, and its rules will appear here.</p></div>`;
      return;
    }
    const v = data.report?.verification || {};
    const used = (v.verified || 0) + (v.verified_relocated || 0);
    const rejected = v.unverified || 0;
    const show = (r) => state.ruleFilter === "all"
      || (state.ruleFilter === "used" && r.verification?.status !== "unverified")
      || (state.ruleFilter === "rejected" && r.verification?.status === "unverified");
    const stages = [1, 2, 3, 4].map((s) => [s, data.rules.filter((r) => r.stage === s && show(r))]).filter(([, l]) => l.length);

    box.innerHTML = `<div class="rb">
      <h1>Rulebook</h1>
      <p class="rb-intro">Every rule StageWise uses, as the model read it from the GRAP schedule. Code then searched the document for each quote. A rule whose quote can't be found is crossed out and never used for any answer.</p>
      <ul class="rb-stats">
        <li><b>${data.rules.length}</b>rules read</li>
        <li><b>${used}</b>quotes found</li>
        <li class="${rejected ? "bad" : ""}"><b>${rejected}</b>rejected</li>
      </ul>
      <div class="filters" role="group" aria-label="Show rules">
        ${[["all", "All rules"], ["used", "Used"], ["rejected", "Rejected"]].map(([k, l]) => `<button type="button" data-filter="${k}" aria-pressed="${state.ruleFilter === k}">${l}</button>`).join("")}
      </div>
      <div class="rb-list enter">${stages.length ? stages.map(([s, list], n) => `
        <section class="rb-stage" style="--i:${n}"><h2>Stage ${ROMAN[s]} <span>${BANDS[s]} air quality</span></h2>
          ${list.map((r) => {
            const [ic, cls, label] = STATUS[r.verification?.status] || STATUS.unverified;
            return `<div class="rb-rule ${r.verification?.status === "unverified" ? "rejected" : ""}">
              <svg class="${cls}" aria-hidden="true"><use href="#${ic}"/></svg>
              <div>
                <p class="summary">${esc(r.plain_summary)}</p>
                <p class="rb-meta">${r.verification?.status === "unverified" ? "" : (OBLIGATION[r.obligation] || [""])[0]}Clause ${esc(r.clause)}, page ${esc(r.source.page)}, ${fmtLines(r.source)}. <span class="${cls}">${label}.</span></p>
                ${r.verification?.notes?.length ? `<p class="rb-meta">${r.verification.notes.map(esc).join(". ")}.</p>` : ""}
              </div>
            </div>`;
          }).join("")}
        </section>`).join("") : `<p class="rb-empty">No rules match this filter.</p>`}</div>
      <p class="rb-meta">Read by ${esc(data.model_id || "Amazon Bedrock")} from ${esc(data.doc_id)}.</p>
    </div>`;
    $$("[data-filter]", box).forEach((b) => (b.onclick = () => { state.ruleFilter = b.dataset.filter; renderRules(); }));
  }

  async function renderAccuracy() {
    try {
      const s = await get("/state");
      const h = s?.accuracy?.headline;
      $("#accuracy").textContent = h && h.rules_total
        ? `Tested on real past orders: ${h.rules_exactly_right} of ${h.rules_total} rules read exactly right, and ${h.orders_exactly_right} of ${h.orders_total} orders.`
        : "";
    } catch { /* footer stays quiet */ }
  }

  function setView(v) {
    state.view = v;
    $$(".tabs button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === v)));
    $(".tabs").dataset.active = v;
    $("#view-family").hidden = v !== "family";
    $("#view-rules").hidden = v !== "rules";
    replay(v === "family" ? $("#view-family") : $("#view-rules"), "view-in");
    if (v === "rules") renderRules();
    syncUrl();
  }

  // ---------------- start ----------------
  $$(".tabs button").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
  document.addEventListener("click", (e) => {
    const r = e.target.closest("[data-retry]");
    if (!r) return;
    if (r.dataset.retry === "rules") { state.rules = null; renderRules(); }
    else if (state.families.length) renderBriefing();
    else start();
  });

  async function start() {
    skeleton();
    try {
      state.families = await get("/families");
    } catch (e) {
      $("#answer").innerHTML = errorBox(`Couldn't load StageWise. ${e.message}`, "start");
      $("#details").innerHTML = "";
      return;
    }
    if (!state.families.some((f) => f.id === state.family)) state.family = state.families[0]?.id;
    renderPicker();
    setView(state.view);
    await renderBriefing();
    renderAccuracy();
    $("#demo-play").onclick = () => runDemo();
    $("#demo-stop").onclick = () => stopDemo();
    if (params.get("demo") === "1") $("#demo-play").focus();
  }

  start();
})();
