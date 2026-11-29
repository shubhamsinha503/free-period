"use strict";
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem("fp." + k)) ?? d; } catch { return d; } },
  set(k, v) { localStorage.setItem("fp." + k, JSON.stringify(v)); },
};
const hexId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");
const DEVICE = store.get("device") || (() => { const id = hexId(); store.set("device", id); return id; })();
const S = Object.assign({ lang: "en", theme: "auto", rate: 0.95, voice: {}, remind: "16:00" }, store.get("settings", {}));
let TOKEN = store.get("token", null), ACCOUNT = null;
const SYNC = ["lang", "theme", "rate", "remind", "name"];
let syncTimer = null;
const saveS = () => {
  store.set("settings", S);
  if (TOKEN) { clearTimeout(syncTimer); syncTimer = setTimeout(() => api("/api/account/prefs", Object.fromEntries(SYNC.map(k => [k, S[k]])), "PUT").catch(() => {}), 800); }
};
const headers = () => Object.assign({ "Content-Type": "application/json", "X-Device": DEVICE }, TOKEN ? { Authorization: "Bearer " + TOKEN } : {});
function sessionExpired() { TOKEN = null; ACCOUNT = null; store.set("token", null); renderAccount(); toast("Your login has expired. Please log in again."); }
const MOOD = { calm: ["😌", "Calm"], okay: ["🙂", "Okay"], tired: ["😴", "Tired"], stressed: ["😣", "Stressed"], overwhelmed: ["😵", "Overwhelmed"] };
const MOOD_HI = { calm: "शांत", okay: "ठीक-ठाक", tired: "थकान", stressed: "तनाव", overwhelmed: "बहुत भारी" };
const KIND_HI = { remark: "टिप्पणी", parent: "अभिभावक संदेश", lesson: "पाठ योजना", homework: "गृहकार्य", leave: "छुट्टी", ptm: "PTM निमंत्रण",
  salary: "वेतन शिकायत", rti: "RTI आवेदन", duty: "अतिरिक्त ड्यूटी", posh: "उत्पीड़न शिकायत", union: "संघ को पत्र" };
const isHindi = t => /[ऀ-ॿ]/.test(t);
let CONFIG = { ai: "demo", tts: false };

async function api(path, body, method) {
  const r = await fetch(path, { method: method || (body ? "POST" : "GET"), body: body && JSON.stringify(body), headers: headers() });
  if (r.status === 401 && TOKEN && !path.startsWith("/api/auth")) sessionExpired();
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Something went wrong. Please try again.");
  return r.json();
}

// POST /api/chat with streaming: calls onDelta with each piece, resolves with the final reply object.
async function chatStream(body, onDelta) {
  const r = await fetch("/api/chat", { method: "POST", body: JSON.stringify({ ...body, stream: true }), headers: headers() });
  if (r.status === 401 && TOKEN) sessionExpired();
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Something went wrong. Please try again.");
  if (!(r.headers.get("content-type") || "").includes("ndjson")) return r.json();  // crisis and safety replies are plain JSON
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "", final = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += value;
    for (let i; (i = buf.indexOf("\n")) >= 0; buf = buf.slice(i + 1)) {
      const m = JSON.parse(buf.slice(0, i));
      if (m.done) final = m; else if (m.delta) onDelta(m.delta);
    }
  }
  if (!final) throw new Error("The reply was cut off. Please try again.");
  return final;
}

function toast(msg) {
  const t = Object.assign(document.createElement("div"), { className: "toast", textContent: msg, role: "status" });
  document.body.append(t); setTimeout(() => t.remove(), 2600);
}

function applyTheme() {
  const dark = S.theme === "dark" || (S.theme === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $('meta[name="theme-color"]').content = dark ? "#0f1615" : "#1f6f6b";
}
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);

/* ---------- sheets ---------- */
function sheet(html, bind) {
  const root = $("#sheetRoot");
  root.innerHTML = `<div class="scrim"><div class="sheet" role="dialog" aria-modal="true"><div class="grab"></div>${html}</div></div>`;
  const scrim = root.firstElementChild;
  scrim.addEventListener("click", e => { if (e.target === scrim || e.target.closest("[data-close]")) closeSheet(); });
  bind?.(root);
  root.querySelector("button, input, select")?.focus();
}
const closeSheet = () => { $("#sheetRoot").innerHTML = ""; };
document.addEventListener("keydown", e => { if (e.key === "Escape") closeSheet(); });

/* ---------- navigation ---------- */
function go(name) {
  $$("[data-screen]").forEach(s => s.hidden = s.dataset.screen !== name);
  $$(".nav button").forEach(b => b.dataset.go === name ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  scrollTo(0, 0);
  if (name === "mood") { loadMood(); loadSleep(); loadReflection(); }
  if (name === "together") loadWall();
  if (name === "home" && !$("#msgs").children.length) renderEmpty();
}
let mode = "reset";
function setMode(m) {
  mode = m; rec?.abort();
  $$("[data-mode]").forEach(b => b.setAttribute("aria-selected", b.dataset.mode === m));
  $("#panelReset").hidden = m !== "reset"; $("#panelWork").hidden = m !== "work";
  $("#kbd").style.visibility = $("#sideBreathe").style.visibility = m === "reset" ? "" : "hidden";
  $("#typeRow").hidden = m !== "reset" || $("#kbd").getAttribute("aria-pressed") !== "true";
  setMic($("#mic"), false);
  if (m === "work") loadRecent();
}
document.addEventListener("click", e => {
  const g = e.target.closest("[data-go]"); if (g) { e.preventDefault(); go(g.dataset.go); }
  const md = e.target.closest("[data-mode]"); if (md) setMode(md.dataset.mode);
  const b = e.target.closest("[data-breathe]"); if (b) breathe(+b.dataset.breathe);
  const gd = e.target.closest("[data-guide]"); if (gd) runGuide(gd.dataset.guide);
  const w = e.target.closest("[data-work]"); if (w) { go("home"); setMode("work"); pickKind(w.dataset.work); }
  const o = e.target.closest("[data-open='settings']"); if (o) openSettings();
  const l = e.target.closest("[data-lang]"); if (l) { S.lang = l.dataset.lang; saveS(); syncLang(); }
});
function syncLang() {
  $$("[data-lang]").forEach(b => b.classList.toggle("on", b.dataset.lang === S.lang));
  if (!talkStarted) renderEmpty();
  greet();
}

/* ---------- home & week ---------- */
function greet() {
  const hi = S.lang === "hi";
  $("#greet").textContent = `${hi ? "नमस्ते" : "Namaste"}${S.name ? ", " + S.name : ""}`;
  $("#greetSub").textContent = hi ? "आज आप कैसा महसूस कर रहे हैं?" : "How are you feeling today?";
}

function drawChart(svg, bars) {
  const w = 320, h = 170, top = 30, bottom = 26, bw = 26, gap = (w - 7 * bw) / 7, maxH = h - top - bottom;
  let out = "";
  bars.forEach((b, i) => {
    const x = gap / 2 + i * (bw + gap), bh = b.score ? Math.max(bw, (b.score / 5) * maxH) : 0, y = h - bottom - bh, today = i === 6;
    out += `<rect x="${x}" y="${top}" width="${bw}" height="${maxH}" rx="${bw / 2}" style="fill:var(--surface2)"/>`;
    if (bh) out += `<rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="${bw / 2}" style="fill:var(${today ? "--teal" : "--sage"})"><title>${b.day}: ${MOOD[b.mood][1]}</title></rect>`;
    if (b.mood) out += `<text x="${x + bw / 2}" y="${Math.max(18, y - 8)}" text-anchor="middle" style="font-size:15px">${MOOD[b.mood][0]}</text>`;
    out += `<text x="${x + bw / 2}" y="${h - 6}" text-anchor="middle" class="${today ? "today" : ""}">${today ? "Today" : b.day}</text>`;
  });
  svg.innerHTML = out;
}

function renderWeek(d) {
  drawChart($("#chart"), d.bars);
  $("#insightText").textContent = d.insight;
  if (d.support) $("#insightText").insertAdjacentHTML("beforeend", ' <a href="tel:14416">Call 14416</a>');
  $("#sampleTag").hidden = !d.sample;
  $("#streak").textContent = `${d.streak} day${d.streak === 1 ? "" : "s"}${d.streak > 1 ? " 🌱" : ""}`;
  const m = d.sample ? null : d.bars[6].mood;
  $("#todayMood").textContent = m ? `${MOOD[m][0]} ${MOOD[m][1]}` : "Not yet";
  $$("#moodToday [data-mood]").forEach(b => b.classList.toggle("on", b.dataset.mood === m));
}
const loadWeek = () => api("/api/moods/week").then(renderWeek).catch(() => {});

/* ---------- voice out ---------- */
let voices = [], audio = null, speakToken = 0;
const loadVoices = () => { voices = window.speechSynthesis ? speechSynthesis.getVoices() : []; };
if (window.speechSynthesis) { loadVoices(); speechSynthesis.onvoiceschanged = loadVoices; }

function bestVoice(lang) {
  const chosen = S.voice[lang];
  if (chosen && chosen !== "ai") { const v = voices.find(v => v.voiceURI === chosen); if (v) return v; }
  const want = lang === "hi" ? "hi-in" : "en-in";
  const score = v => (/natural|neural/i.test(v.name) ? 4 : 0) + (/online|google/i.test(v.name) ? 2 : 0)
    + (v.lang.toLowerCase().replace("_", "-") === want ? 2 : 0);
  return voices.filter(v => v.lang.toLowerCase().startsWith(lang === "hi" ? "hi" : "en")).sort((a, b) => score(b) - score(a))[0];
}

function stopSpeaking() { speakToken++; window.speechSynthesis?.cancel(); if (audio) { audio.pause(); audio = null; } }

async function speak(text, lang, onend = () => {}) {
  stopSpeaking();
  const token = speakToken, done = () => token === speakToken && onend();
  if (S.voice[lang] === "ai" && CONFIG.tts) {
    try {
      const r = await fetch("/api/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
      if (r.ok && token === speakToken) {
        audio = new Audio(URL.createObjectURL(await r.blob()));
        audio.onended = done; await audio.play(); return;
      }
    } catch { /* fall back to the browser voice */ }
  }
  sayParts(text, lang, done);
}

// Queue browser speech without cancelling what is already playing; returns the last utterance.
function sayParts(text, lang, done = () => {}) {
  if (!window.speechSynthesis) return done();
  // Chrome cuts off long utterances, so speak sentence by sentence
  const parts = text.split(/(?<=[.!?।])\s+/).filter(p => p.trim()), v = bestVoice(lang);
  if (!parts.length) return done();
  let u;
  parts.forEach((p, i) => {
    u = new SpeechSynthesisUtterance(p);
    u.lang = lang === "hi" ? "hi-IN" : "en-IN"; u.rate = S.rate; if (v) u.voice = v;
    if (i === parts.length - 1) u.onend = done;
    speechSynthesis.speak(u);
  });
  return u;
}
const replyLang = t => /[ऀ-ॿ]/.test(t) ? "hi" : "en";

/* ---------- voice in ---------- */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null;
function setMic(btn, on) {
  btn.classList.toggle("on", on);
  btn.querySelector("use").setAttribute("href", on ? "#i-stop" : "#i-mic");
  btn.setAttribute("aria-label", on ? "Stop listening" : "Speak");
  const hi = S.lang === "hi";
  $("#micLabel").textContent = on ? (hi ? "सुन रहे हैं… रोकने के लिए टैप करें" : "Listening… tap to stop")
    : mode === "work" ? (hi ? "अपने नोट्स बोलें" : "Tap to dictate notes") : (hi ? "बोलने के लिए टैप करें" : "Tap to talk");
  if (!on) $("#live").hidden = true;
}
function listen(btn, onInterim, onFinal) {
  if (!SR) return toast("Voice input needs Chrome or Edge. You can type instead.");
  if (rec) return rec.stop();
  stopSpeaking();
  let heard = "";
  rec = new SR();
  rec.lang = S.lang === "hi" ? "hi-IN" : "en-IN"; rec.interimResults = true; rec.continuous = false;
  rec.onresult = e => { heard = [...e.results].map(r => r[0].transcript).join(" ").trim(); onInterim(heard); };
  rec.onerror = e => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") toast("Microphone is blocked. Allow it in your browser settings.");
    else if (!["no-speech", "aborted"].includes(e.error)) toast("I didn't catch that. Try again?");
  };
  rec.onend = () => { rec = null; setMic(btn, false); onFinal(heard); };
  try { rec.start(); setMic(btn, true); } catch { rec = null; }
}

/* ---------- loading animation ---------- */
const WAIT = {
  talk: { en: ["Listening closely…", "Thinking about what you said…", "Finding the right words…"],
          hi: ["ध्यान से सुन रहे हैं…", "आपकी बात पर सोच रहे हैं…", "सही शब्द ढूंढ रहे हैं…"] },
  work: { en: ["Reading your notes…", "Polishing the wording…", "Almost ready…"],
          hi: ["आपके नोट्स पढ़ रहे हैं…", "शब्दों को सुधार रहे हैं…", "बस तैयार है…"] },
};
// Fill el with a breathing orb and a status line that changes every few seconds; stops once the line is gone.
function thinking(el, kind) {
  const msgs = WAIT[kind][S.lang] || WAIT[kind].en;
  el.innerHTML = `<span class="thinking" role="status"><span class="torb" aria-hidden="true"></span><span class="tmsg">${msgs[0]}</span></span>`;
  let i = 0;
  const t = setInterval(() => {
    const m = el.querySelector(".tmsg");
    if (!m) return clearInterval(t);
    m.classList.remove("swap"); void m.offsetWidth; m.classList.add("swap");
    m.textContent = msgs[++i % msgs.length];
  }, 2800);
}

/* ---------- talk ---------- */
let session = hexId(), talkStarted = false, busy = false, handsFree = false, offered = new Set();
const LETTER_OFFER = {
  salary: ["Want to act on this? I can draft a salary complaint to the District Education Officer, or an RTI request asking why it's delayed.", "rti"],
  duty: ["The RTE Act limits non-teaching duty. I can draft a polite letter asking for it to be reassigned.", null],
  posh: ["You don't have to put up with this. I can help you draft a written complaint, to keep on record or send when you're ready.", null],
  union: ["You're not the only one. I can draft a letter asking your teachers' union to raise this together.", null],
};
// AI saw possible concern: keep the real reply, and put the helpline within reach without alarming anyone.
function careCard() {
  const c = Object.assign(document.createElement("div"), { className: "care" });
  c.innerHTML = `<p>${S.lang === "hi" ? "अगर कभी सब बहुत भारी लगे, तो टेली मानस 14416 पर बात करें। मुफ़्त और 24×7।" : "If it ever feels like too much, Tele MANAS 14416 is free and open 24×7."}</p>
    <div class="row"><a class="chip" href="tel:14416"><svg class="i"><use href="#i-phone"/></svg>14416</a>
    <button class="chip" data-crisis>${S.lang === "hi" ? "मुझे खुद को नुकसान पहुँचाने के विचार आ रहे हैं" : "I'm having thoughts of hurting myself"}</button></div>`;
  c.querySelector("[data-crisis]").onclick = showCrisis;
  $("#msgs").append(c);
}
function letterCard(kind) {
  const [text, also] = LETTER_OFFER[kind], c = Object.assign(document.createElement("div"), { className: "offer" });
  c.innerHTML = `<svg class="i"><use href="#i-pen"/></svg><p>${text}</p>
    <div class="row"><button class="chip on" data-work="${kind}">Draft ${KINDS[kind][1].toLowerCase()}</button>
    ${also ? `<button class="chip" data-work="${also}">Draft ${KINDS[also][1]}</button>` : ""}</div>`;
  $("#msgs").append(c); c.scrollIntoView({ behavior: "smooth", block: "end" });
}
const SUGGEST = {
  en: ["I'm exhausted after checking copies all day", "My salary hasn't come for three months", "BLO duty is eating all my time", "The principal humiliated me today"],
  hi: ["आज बहुत थकान है, कॉपियाँ खत्म ही नहीं होतीं", "तीन महीने से वेतन नहीं आया", "बीएलओ ड्यूटी ने सारा समय खा लिया", "आज मन बहुत भारी है"],
};
function renderEmpty() {
  talkStarted = false;
  $("#msgs").innerHTML = `<div class="empty">
    <svg viewBox="0 0 120 80" width="120" aria-hidden="true"><circle cx="60" cy="38" r="26" style="fill:var(--sageSoft)"/><path d="M40 52c0-16 10-26 26-28-2 16-10 26-26 28z" style="fill:var(--sage)"/><path d="M40 52l14-14" style="stroke:var(--surface);stroke-width:2"/><path d="M10 66c15-8 30-8 50 0s35 8 50 0" style="fill:none;stroke:var(--teal2);stroke-width:3;stroke-linecap:round"/></svg>
    <h2>${S.lang === "hi" ? "आज कैसा रहा?" : "How was today, really?"}</h2>
    <p class="muted">${S.lang === "hi" ? "नीचे माइक दबाइए और जो मन में है, कह दीजिए।" : "Tap the mic below and say it the way it is. Nothing is too small."}</p>
    <div class="suggest">${SUGGEST[S.lang].map(s => `<button class="chip" data-say="${esc(s)}">${esc(s)}</button>`).join("")}</div></div>`;
  $$("[data-say]").forEach(b => b.onclick = () => sendTalk(b.dataset.say));
}

function bubble(role, text) {
  if (!talkStarted) { $("#msgs").innerHTML = ""; talkStarted = true; }
  const el = Object.assign(document.createElement("div"), { className: "bubble " + (role === "user" ? "me" : "ai") });
  el.textContent = text;
  $("#msgs").append(el); el.scrollIntoView({ behavior: "smooth", block: "end" });
  return el;
}

function typewrite(el, text) {
  return new Promise(res => {
    const step = Math.max(1, Math.ceil(text.length / 70)); let i = 0;  // ~1.2s regardless of length
    const t = setInterval(() => { i += step; el.textContent = text.slice(0, i); if (i >= text.length) { clearInterval(t); res(); } }, 16);
  });
}

async function sendTalk(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true;
  bubble("user", text);
  $("#talkText").value = ""; autoGrow();
  const typing = bubble("ai", ""); typing.classList.add("wait"); thinking(typing, "talk");
  stopSpeaking();
  const token = speakToken, afterSpeech = () => { if (token === speakToken && handsFree && $("#crisis").hidden && $("#breathe").hidden) talkListen(); };
  const live = !(S.voice[S.lang] === "ai" && CONFIG.tts) && !!window.speechSynthesis;  // speak sentences as they stream in
  let el = null, shown = "", spoken = 0, lastU = null;
  try {
    const d = await chatStream({ session, text, lang: S.lang, name: S.name || "" }, piece => {
      if (!el) { typing.remove(); el = bubble("ai", ""); el.classList.add("streaming"); }
      shown += piece; el.textContent = shown; el.scrollIntoView({ block: "end" });
      const m = live && token === speakToken && shown.slice(spoken).match(/^[\s\S]*[.!?।](?=\s)/);
      if (m) { lastU = sayParts(m[0], replyLang(shown)) || lastU; spoken += m[0].length; }
    });
    typing.remove();
    if (d.crisis) return showCrisis();
    const streamed = !!el && d.source === "llm";
    if (!el) el = bubble("ai", "");
    el.classList.remove("streaming");
    if (streamed) el.textContent = d.reply; else await typewrite(el, d.reply);
    const replay = Object.assign(document.createElement("button"), { className: "replay", title: "Listen again", innerHTML: '<svg class="i"><use href="#i-speaker"/></svg>' });
    replay.setAttribute("aria-label", "Listen again");
    replay.onclick = () => speak(d.reply, d.lang);
    el.append(replay);
    if (d.amber) amberCard();
    if (d.care) careCard();
    if (d.letter && !offered.has(d.letter)) { offered.add(d.letter); letterCard(d.letter); }
    el.scrollIntoView({ behavior: "smooth", block: "end" });
    if (!streamed || !live) speak(d.reply, d.lang, afterSpeech);
    else if (shown.slice(spoken).trim()) sayParts(shown.slice(spoken), replyLang(shown), afterSpeech);
    else if (lastU && speechSynthesis.speaking) lastU.onend = afterSpeech;
    else afterSpeech();
  } catch (e) {
    el?.classList.remove("streaming"); typing.classList.remove("wait");
    typing.textContent = navigator.onLine ? e.message : "You're offline. I'll be here when you're back. Breathing still works.";
  } finally { busy = false; }
}

function amberCard() {
  const c = Object.assign(document.createElement("div"), { className: "amber" });
  c.innerHTML = `<b>You deserve support right now.</b>
    <a class="btn green" href="tel:14416"><svg class="i"><use href="#i-phone"/></svg><span class="bi" data-hi="टेली मानस से बात करें">Talk to Tele MANAS 14416</span></a>
    <button class="btn soft"><span class="bi" data-hi="हां, ऐसे विचार आ रहे हैं">Yes, I'm having those thoughts</span></button>`;
  c.querySelector("button").onclick = showCrisis;
  $("#msgs").append(c);
}

const showLive = t => { $("#live").hidden = !t; $("#live").textContent = t; };
function talkListen() {
  listen($("#mic"), showLive, t => { if (t) sendTalk(t); else if (handsFree) setHandsFree(false); });
}
function workListen() {
  const base = $("#workText").value ? $("#workText").value + " " : "";
  listen($("#mic"), t => { showLive(t); $("#workText").value = base + t; }, t => { if (t) polish(); });
}
function setHandsFree(on) {
  handsFree = on;
  $("#handsFree").classList.toggle("on", on); $("#handsFree").setAttribute("aria-pressed", on);
}
function newChat() { stopSpeaking(); session = hexId(); offered = new Set(); renderEmpty(); }
const autoGrow = () => { const t = $("#talkText"); t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 120) + "px"; };

$("#mic").onclick = () => mode === "work" ? workListen() : talkListen();
$("#kbd").onclick = () => {
  const on = $("#kbd").getAttribute("aria-pressed") !== "true";
  $("#kbd").setAttribute("aria-pressed", on); $("#typeRow").hidden = !on;
  if (on) $("#talkText").focus();
};
$("#talkSend").onclick = () => sendTalk($("#talkText").value);
$("#talkText").addEventListener("input", autoGrow);
$("#talkText").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendTalk($("#talkText").value); } });
$("#newChat").onclick = newChat;
$("#endChat").onclick = () => openMood(talkStarted ? session : null);
$("#handsFree").onclick = () => {
  setHandsFree(!handsFree);
  if (handsFree) { toast("Hands-free on: I'll listen again after each reply."); if (!rec) talkListen(); }
};

/* ---------- crisis ---------- */
function showCrisis() {
  stopSpeaking(); setHandsFree(false); rec?.abort(); closeSheet();
  $("#crisis").hidden = false; $("#crisis .call").focus();
}
$("#closeCrisis").onclick = () => { $("#crisis").hidden = true; };

/* ---------- breathing ---------- */
let bTimer = null;
const fmt = t => `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
function breathe(total) {
  stopSpeaking(); rec?.abort();
  const L = S.lang === "hi" ? ["सांस अंदर लें", "सांस छोड़ें"] : ["Breathe in", "Breathe out"];
  const orb = $("#orb");
  $("#breathe").hidden = false; $("#stopBreath").focus();
  let t = total;
  const tick = () => {
    const el = total - t, s = el % 10, inPhase = s < 4;  // 4 s in, 6 s out
    if (s === 0 || s === 4) { orb.classList.toggle("in", inPhase); navigator.vibrate?.(inPhase ? 40 : [20, 80, 20]); }
    $("#phase").textContent = L[inPhase ? 0 : 1];
    $("#pcount").textContent = inPhase ? 4 - s : 10 - s;
    $("#count").textContent = fmt(t) + (S.lang === "hi" ? " बाकी" : " left");
    if (t-- <= 0) endBreathe();
  };
  tick(); bTimer = setInterval(tick, 1000);
}
function endBreathe() {
  api("/api/activity", { kind: "breathe" }).catch(() => {});
  clearInterval(bTimer); $("#breathe").hidden = true; $("#orb").classList.remove("in");
  openMood(talkStarted ? session : null);
}
$("#stopBreath").onclick = endBreathe;

/* ---------- mood ---------- */
const moodGrid = () => Object.entries(MOOD).map(([k, [e, l]]) => `<button data-mood="${k}" aria-label="${l}"><span aria-hidden="true">${e}</span><span class="bi" data-hi="${MOOD_HI[k]}">${l.replace("whelmed", "&shy;whelmed")}</span></button>`).join("");
async function saveMood(mood, sess) {
  try {
    const d = await api("/api/mood", { mood, session: sess });
    closeSheet(); renderWeek(d);
    toast(d.streak > 1 ? `Saved. ${d.streak} days in a row 🌱` : "Saved. Be gentle with yourself today 🌱");
    if (sess) { newChat(); go("mood"); }
  } catch (e) { toast(e.message); }
}
function openMood(sess) {
  stopSpeaking();
  sheet(`<h2>How do you feel now?</h2><p class="muted">One tap. Over time it shows you your week.</p>
    <div class="moods">${moodGrid()}</div>
    <button class="btn ghost block" data-close><span class="bi" data-hi="छोड़ें">Skip</span></button>`, root => {
    root.querySelectorAll("[data-mood]").forEach(b => b.onclick = () => saveMood(b.dataset.mood, sess));
  });
}
$("#moodToday").innerHTML = moodGrid();
$$("#moodToday [data-mood]").forEach(b => b.onclick = () => saveMood(b.dataset.mood, null));

/* ---------- work ---------- */
const KINDS = {
  remark: ["i-star", "Remark", "Say: “Remark for Aarav: strong in maths, needs to talk less in class.”"],
  parent: ["i-share", "Parent msg", "Say: “Riya hasn't submitted homework for two weeks, please check.”"],
  lesson: ["i-cap", "Lesson plan", "Say: “Class 6 fractions, 40 minutes, with a group activity.”"],
  homework: ["i-clip", "Homework", "Say: “Maths exercise 4.2 questions 1 to 5, learn the English poem.”"],
  leave: ["i-cal", "Leave", "Say: “Two days leave on 12 and 13 December for a family wedding.”"],
  ptm: ["i-users", "PTM invite", "Say: “Saturday 14 December, 10 to 1, in classroom 6B.”"],
  salary: ["i-clip", "Salary complaint", "Say: “Salary not paid since August. I asked the principal twice in September.” Missing details become [placeholders]."],
  rti: ["i-info", "RTI request", "Say: “I want to know why my salary from August to October is pending and when it will be paid.”"],
  duty: ["i-cal", "Extra duty", "Say: “I’ve been given survey work every afternoon this month on top of my classes.”"],
  posh: ["i-flag", "Harassment complaint", "Say what happened, when, where, and who saw it. Only you decide whether to send it."],
  union: ["i-users", "Union letter", "Say: “Five of us on contract haven’t been paid for three months.”"],
};
let workKind = "remark";
const LETTER_KINDS = ["salary", "rti", "duty", "posh", "union"];
const kindBtn = ([k, [ic, label]]) => `<button class="kind" data-kind="${k}"><svg class="i"><use href="#${ic}"/></svg><span class="bi" data-hi="${KIND_HI[k]}">${label}</span></button>`;
$("#kinds").innerHTML = Object.entries(KINDS).filter(([k]) => !LETTER_KINDS.includes(k)).map(kindBtn).join("") +
  `<p class="kindhead"><b>Fix the cause</b><span>Letters that act on the problem itself</span></p>` +
  Object.entries(KINDS).filter(([k]) => LETTER_KINDS.includes(k)).map(kindBtn).join("");
$$("[data-kind]").forEach(b => b.onclick = () => pickKind(b.dataset.kind));
function pickKind(k) {
  workKind = k;
  $$("[data-kind]").forEach(b => b.classList.toggle("on", b.dataset.kind === k));
  $("#kindHint").textContent = KINDS[k][2];
}
pickKind("remark");

async function polish() {
  const text = $("#workText").value.trim();
  if (!text) return toast("Say or type your notes first.");
  const btn = $("#workGo"); btn.disabled = true; btn.classList.add("busy"); btn.querySelector(".bi").textContent = "Polishing…";
  $("#workOut").hidden = false; $("#workOut").classList.add("loading"); thinking($("#workWait"), "work");
  $("#workOut").scrollIntoView({ behavior: "smooth" });
  try {
    const d = await api("/api/work", { kind: workKind, text, lang: S.lang, teacher: S.name || "" });
    if (d.crisis) return showCrisis();
    showOutput(d.output, d.source === "llm" ? "AI polished" : "Template");
    loadRecent();
  } catch (e) { toast(e.message); if (!$("#workResult").value) $("#workOut").hidden = true; }
  finally { $("#workOut").classList.remove("loading"); $("#workWait").innerHTML = ""; btn.disabled = false; btn.classList.remove("busy"); btn.querySelector(".bi").textContent = "Polish it"; }
}
function showOutput(text, source = "") {
  $("#workOut").hidden = false; $("#workResult").value = text; $("#workSource").textContent = source;
  const t = $("#workResult"); t.style.height = "auto"; t.style.height = t.scrollHeight + 4 + "px";
  $("#workOut").scrollIntoView({ behavior: "smooth" });
}
$("#workGo").onclick = polish;
$("#copy").onclick = async () => {
  const v = $("#workResult").value;
  try { await navigator.clipboard.writeText(v); } catch { $("#workResult").select(); document.execCommand("copy"); }
  toast("Copied");
};
$("#wa").onclick = () => window.open("https://wa.me/?text=" + encodeURIComponent($("#workResult").value), "_blank");
$("#readOut").onclick = () => { const v = $("#workResult").value; speak(v, isHindi(v) ? "hi" : "en"); };
$("#workNew").onclick = () => { $("#workOut").hidden = true; $("#workText").value = ""; $("#workText").focus(); };

const when = iso => new Date(iso).toLocaleString("en-IN", { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
async function loadRecent() {
  try {
    const items = await api("/api/work");
    $("#recentCard").hidden = !items.length;
    $("#recent").innerHTML = items.map((w, i) => `<button class="item" data-i="${i}"><span class="em"><svg class="i"><use href="#${KINDS[w.kind][0]}"/></svg></span>
      <span class="tx"><b>${esc(w.output.split("\n").find(l => l.trim()) || "")}</b><span>${KINDS[w.kind][1]} · ${when(w.created)}</span></span></button>`).join("");
    $$("#recent [data-i]").forEach(b => b.onclick = () => { const w = items[b.dataset.i]; pickKind(w.kind); showOutput(w.output, "Saved"); });
  } catch { /* offline: keep what is shown */ }
}

/* ---------- mood screen: week + past conversations ---------- */
async function loadMood() {
  loadWeek(); loadWorkload();
  try {
    const list = await api("/api/sessions");
    $("#sessCount").textContent = list.length;
    $("#sessions").innerHTML = list.length ? list.map((s, i) => `<button class="item" data-s="${i}"><span class="em">${s.mood ? MOOD[s.mood][0] : "💬"}</span>
      <span class="tx"><b>${esc(s.preview || "Conversation")}</b><span>${when(s.started)} · ${s.count} messages</span></span></button>`).join("")
      : `<p class="muted">No conversations yet. <a href="#" data-go="home">Take your first free period.</a></p>`;
    $$("#sessions [data-s]").forEach(b => b.onclick = async () => {
      const s = list[b.dataset.s], msgs = await api("/api/sessions/" + s.session);
      sheet(`<h2>${when(s.started)}</h2><p class="muted small">${s.mood ? "Felt " + MOOD[s.mood][1].toLowerCase() + " afterwards" : ""}</p>
        <div class="msgs">${msgs.map(m => `<div class="bubble ${m.role === "user" ? "me" : "ai"}">${esc(m.content)}</div>`).join("")}</div>
        <button class="btn soft block" data-close><span class="bi" data-hi="बंद करें">Close</span></button>`);
    });
  } catch { /* offline */ }
}

/* ---------- account ---------- */
function renderAccount() {
  const el = $("#accountCard");
  if (!el) return;
  el.innerHTML = ACCOUNT
    ? `<h2>Your account</h2><p class="muted">Signed in as <b>${esc(ACCOUNT.email)}</b>. Your journal, moods, timetable and settings follow you to any phone.</p>
       <button class="btn ghost block" id="logoutBtn"><span class="bi" data-hi="लॉग आउट">Log out</span></button>`
    : `<h2>Keep your journal safe</h2><p class="muted">Create a free account to use Free Period on more than one phone, and keep your journal if you clear this browser. Only you can see it.</p>
       <div class="actions"><button class="btn" data-auth="signup"><span class="bi" data-hi="खाता बनाएं">Create account</span></button>
       <button class="btn soft" data-auth="login"><span class="bi" data-hi="लॉग इन">Log in</span></button></div>`;
  el.querySelectorAll("[data-auth]").forEach(b => b.onclick = () => openAuth(b.dataset.auth));
  el.querySelector("#logoutBtn")?.addEventListener("click", logout);
}

function openAuth(mode) {
  const up = mode === "signup";
  sheet(`<h2>${up ? "Create your account" : "Welcome back"}</h2>
    <p class="muted small">${up ? "Everything you've saved on this phone moves into your account." : "Anything saved on this phone is added to your account."}</p>
    <form id="authForm" class="authform" novalidate>
      <label for="aEmail">Email</label><input class="field" id="aEmail" type="email" autocomplete="email" inputmode="email" required>
      <label for="aPw">Password</label><input class="field" id="aPw" type="password" minlength="8" autocomplete="${up ? "new-password" : "current-password"}" required>
      ${up ? `<p class="muted small" style="margin:0">At least 8 characters.</p>` : ""}
      <p class="err" id="aErr" role="alert" hidden></p>
      <button class="btn block" type="submit"><span class="bi" data-hi="${up ? "खाता बनाएं" : "लॉग इन"}">${up ? "Create account" : "Log in"}</span></button>
    </form>
    <button class="btn ghost block" id="aSwitch">${up ? "Already have an account? Log in" : "New here? Create an account"}</button>`, root => {
    root.querySelector("#aSwitch").onclick = () => openAuth(up ? "login" : "signup");
    root.querySelector("#authForm").onsubmit = async e => {
      e.preventDefault();
      const btn = e.target.querySelector("button[type=submit]"), err = root.querySelector("#aErr");
      btn.disabled = true; btn.classList.add("busy"); err.hidden = true;
      try {
        const d = await api("/api/auth/" + mode, { email: root.querySelector("#aEmail").value, password: root.querySelector("#aPw").value });
        TOKEN = d.token; store.set("token", TOKEN); ACCOUNT = { email: d.email };
        if (up) saveS(); else { Object.assign(S, d.prefs); store.set("settings", S); applyTheme(); syncLang(); }
        closeSheet(); renderAccount(); loadWeek(); loadMood(); renderComposer(); loadSleep(); loadWorkload();
        toast(up ? "Account created. Your journal is safe 🌱" : "Welcome back 🌱");
      } catch (x) { err.textContent = x.message; err.hidden = false; }
      finally { btn.disabled = false; btn.classList.remove("busy"); }
    };
  });
}

async function logout() {
  await api("/api/auth/logout", {}).catch(() => {});
  TOKEN = null; ACCOUNT = null; store.set("token", null);
  newChat(); renderAccount(); renderComposer(); loadWeek(); loadSleep(); loadWorkload(); toast("Logged out. Your journal stays safe in your account.");
}

/* ---------- timetable & workload ---------- */
const TT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
let TT = null;
async function loadWorkload() {
  try { renderWorkload(await api("/api/workload")); } catch { /* offline */ }
}
function renderWorkload(w) {
  TT = w.timetable; WL = w; updateFreeNow();
  $("#editTT").hidden = !TT;
  if (!TT) {
    $("#weekBody").innerHTML = `<p class="muted">Add your weekly timetable and see your teaching hours, your heaviest day, and how your workload links to your mood.</p>
      <button class="btn block" id="addTT"><svg class="i"><use href="#i-cal"/></svg><span class="bi" data-hi="समय-सारणी जोड़ें">Add my timetable</span></button>`;
    $("#addTT").onclick = () => openTimetable();
    return;
  }
  const max = Math.max(...Object.values(w.per_day), 1);
  $("#weekBody").innerHTML = `
    <div class="stats tight"><div><span>Periods / week</span><b>${w.teaching}</b></div><div><span>Hours in class</span><b>${w.hours}</b></div>
      <div><span>Heaviest</span><b>${w.heaviest || "-"}</b></div></div>
    <div class="load">${TT_DAYS.map(d => `<div class="${d === w.heaviest ? "hot" : ""}"><i style="height:${Math.round(100 * w.per_day[d] / max)}%"></i><b>${w.per_day[d]}</b><span>${d}</span></div>`).join("")}</div>
    ${w.free_today.length ? `<p class="freetoday"><svg class="i"><use href="#i-leaf"/></svg>Free today: period${w.free_today.length > 1 ? "s" : ""} ${w.free_today.join(", ")}. Take one minute for yourself in one of them.</p>` : ""}
    <div class="insight inline"><span class="ic"><svg class="i"><use href="#i-bulb"/></svg></span><p>${esc(w.insight)}</p></div>
    <button class="btn soft block" id="breaksIcs" style="margin-top:14px"><svg class="i"><use href="#i-cal"/></svg><span class="bi" data-hi="खाली पीरियड में याद दिलाएं">Remind me in my free periods</span></button>
    <p class="muted small" style="margin:8px 0 0">Adds a weekly 1-minute reminder to your phone's calendar in each free period${TT.start ? `, from your ${TT.start} start` : ""}.</p>`;
  $("#breaksIcs").onclick = downloadBreaks;
}
$("#editTT").onclick = () => openTimetable();

function openTimetable() {
  let tt = Object.assign({ start: "08:00", lunch_after: 0, lunch_minutes: 30 },
    JSON.parse(JSON.stringify(TT || { periods: 8, minutes: 40, days: Object.fromEntries(TT_DAYS.map(d => [d, Array(8).fill(0)])) })));
  const opts = (vals, cur) => vals.map(v => `<option value="${v}" ${v === cur ? "selected" : ""}>${v}</option>`).join("");
  sheet(`<h2>Your weekly timetable</h2>
    <p class="muted small">Tap each period you teach. Leave free periods blank.</p>
    ${CONFIG.vision ? `<label class="btn soft block" id="ttPhotoBtn"><svg class="i"><use href="#i-cal"/></svg><span class="bi" data-hi="फ़ोटो से भरें">Fill from a photo</span>
      <input type="file" accept="image/*" id="ttPhoto" hidden></label><p class="muted small" id="ttPhotoMsg" style="margin:8px 0 0"></p>` : ""}
    <div class="row nowrap ttopts"><label>Periods a day <select class="field" id="ttN">${opts([4, 5, 6, 7, 8, 9, 10], tt.periods)}</select></label>
      <label>Minutes each <select class="field" id="ttM">${opts([30, 35, 40, 45, 50, 55, 60], tt.minutes)}</select></label></div>
    <div class="row nowrap ttopts"><label>School starts <input class="field" type="time" id="ttStart" value="${tt.start}"></label>
      <label>Lunch after <select class="field" id="ttLunch"></select></label>
      <label>Lunch mins <select class="field" id="ttLunchM">${opts([15, 20, 25, 30, 40, 45, 60], tt.lunch_minutes)}</select></label></div>
    <div class="ttgrid" id="ttGrid"></div>
    <button class="btn block" id="ttSave"><span class="bi" data-hi="सेव करें">Save timetable</span></button>
    <button class="btn ghost block" data-close><span class="bi" data-hi="रद्द करें">Cancel</span></button>`, root => {
    const draw = () => {
      if (tt.lunch_after >= tt.periods) tt.lunch_after = 0;
      root.querySelector("#ttLunch").innerHTML = `<option value="0">No lunch</option>` + Array.from({ length: tt.periods - 1 }, (_, i) =>
        `<option value="${i + 1}" ${tt.lunch_after === i + 1 ? "selected" : ""}>P${i + 1}</option>`).join("");
      root.querySelector("#ttGrid").innerHTML = `<span></span>${TT_DAYS.map(d => `<b>${d}</b>`).join("")}` +
        Array.from({ length: tt.periods }, (_, p) => `<span>P${p + 1}</span>` + TT_DAYS.map(d =>
          `<button type="button" data-d="${d}" data-p="${p}" aria-pressed="${!!tt.days[d][p]}" aria-label="${d} period ${p + 1}${tt.days[d][p] ? ", teaching" : ", free"}"></button>`).join("")).join("");
      root.querySelectorAll("#ttGrid [data-d]").forEach(b => b.onclick = () => { const { d, p } = b.dataset; tt.days[d][p] = tt.days[d][p] ? 0 : 1; draw(); });
    };
    const resize = n => { tt.periods = n; TT_DAYS.forEach(d => { const r = tt.days[d] || []; tt.days[d] = r.slice(0, n).concat(Array(Math.max(0, n - r.length)).fill(0)); }); };
    resize(tt.periods); draw();
    root.querySelector("#ttN").onchange = e => { resize(+e.target.value); draw(); };
    root.querySelector("#ttM").onchange = e => { tt.minutes = +e.target.value; };
    root.querySelector("#ttStart").onchange = e => { tt.start = e.target.value || "08:00"; };
    root.querySelector("#ttLunch").onchange = e => { tt.lunch_after = +e.target.value; };
    root.querySelector("#ttLunchM").onchange = e => { tt.lunch_minutes = +e.target.value; };
    root.querySelector("#ttPhoto")?.addEventListener("change", async e => {
      const f = e.target.files[0], msg = root.querySelector("#ttPhotoMsg");
      if (!f) return;
      msg.textContent = "Reading your timetable…";
      try {
        const d = await api("/api/timetable/photo", { image: await shrinkImage(f) });
        tt = { ...d.timetable, minutes: tt.minutes, start: tt.start, lunch_after: 0, lunch_minutes: tt.lunch_minutes }; root.querySelector("#ttN").value = tt.periods; draw();
        msg.textContent = "Done. Please check each day, fix anything that's wrong, then save.";
      } catch (x) { msg.textContent = x.message; }
      e.target.value = "";
    });
    root.querySelector("#ttSave").onclick = async () => {
      try { renderWorkload(await api("/api/timetable", tt, "PUT")); closeSheet(); toast("Timetable saved 🌱"); }
      catch (x) { toast(x.message); }
    };
  });
}

// Downscale a phone photo to <=1600px JPEG before upload: smaller, faster, and enough to read a timetable.
function shrinkImage(file) {
  return new Promise((res, rej) => {
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1600 / Math.max(img.width, img.height)), c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(img.src); res(c.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => rej(new Error("That file isn't a photo I can open."));
    img.src = URL.createObjectURL(file);
  });
}

/* ---------- guided resets: grounding, muscle relaxation, stretch ---------- */
const GUIDES = {
  ground: { title: ["5-4-3-2-1 grounding", "5-4-3-2-1 ग्राउंडिंग"], steps: [
    ["Look around slowly. Name 5 things you can see.", "धीरे से चारों ओर देखिए। 5 चीज़ें जो आपको दिख रही हैं, उनके नाम लीजिए।", 15],
    ["Notice 4 things you can feel. Your feet on the floor, the chair, your clothes, the air.", "4 चीज़ें महसूस कीजिए। ज़मीन पर पैर, कुर्सी, कपड़े, हवा।", 15],
    ["Listen for 3 things you can hear, near and far.", "3 आवाज़ें सुनिए, पास की और दूर की।", 15],
    ["Find 2 things you can smell, or 2 smells you like.", "2 चीज़ें सूंघिए, या 2 खुशबू याद कीजिए जो आपको पसंद हैं।", 12],
    ["Notice 1 thing you can taste, or take one slow sip of water.", "1 स्वाद पर ध्यान दीजिए, या पानी का एक धीमा घूंट लीजिए।", 12],
    ["You are here, in this room, right now. Take one slow breath out.", "आप यहीं हैं, इसी कमरे में, इसी पल में। एक लंबी सांस छोड़िए।", 10]] },
  relax: { title: ["3-minute muscle relaxation", "3 मिनट मांसपेशियों का आराम"], steps: [
    ["Sit comfortably. Let your eyes close or look down softly.", "आराम से बैठिए। आंखें बंद कीजिए या नीचे देखिए।", 10],
    ["Make tight fists with both hands. Hold.", "दोनों हाथों की मुट्ठी कसकर बंद कीजिए। रोकिए।", 7],
    ["Let go. Feel your hands go loose and warm.", "छोड़ दीजिए। हाथों को ढीला और गर्म महसूस कीजिए।", 15],
    ["Lift your shoulders up to your ears. Hold.", "कंधों को कानों तक उठाइए। रोकिए।", 7],
    ["Drop them. Let the weight melt away.", "छोड़ दीजिए। सारा भार उतर जाने दीजिए।", 15],
    ["Scrunch your face: eyes, nose, jaw. Hold.", "चेहरे को सिकोड़िए: आंखें, नाक, जबड़ा। रोकिए।", 7],
    ["Release. Let your jaw hang a little loose.", "छोड़िए। जबड़े को थोड़ा ढीला रहने दीजिए।", 15],
    ["Tighten your stomach. Hold.", "पेट को कसिए। रोकिए।", 7],
    ["Let go, and breathe slowly into your belly.", "छोड़िए, और पेट में धीरे से सांस लीजिए।", 15],
    ["Press your feet into the floor and tighten your legs. Hold.", "पैरों को ज़मीन पर दबाइए और टांगें कसिए। रोकिए।", 7],
    ["Release. Feel your whole body heavy and calm.", "छोड़िए। पूरे शरीर को भारी और शांत महसूस कीजिए।", 15],
    ["Take one more slow breath. When you're ready, open your eyes.", "एक और धीमी सांस लीजिए। जब तैयार हों, आंखें खोलिए।", 12]] },
  stretch: { title: ["1-minute stretch", "1 मिनट स्ट्रेच"], steps: [
    ["Tilt your head gently towards your left shoulder.", "सिर को धीरे से बाएं कंधे की ओर झुकाइए।", 10],
    ["Now towards your right shoulder.", "अब दाएं कंधे की ओर।", 10],
    ["Roll your shoulders back, slowly, five times.", "कंधों को धीरे-धीरे पांच बार पीछे घुमाइए।", 12],
    ["Reach both arms up high, and stretch tall.", "दोनों हाथ ऊपर उठाइए और लंबा खिंचाव दीजिए।", 10],
    ["Stretch your fingers wide, then make soft fists. Repeat.", "उंगलियां फैलाइए, फिर हल्की मुट्ठी बनाइए। दोहराइए।", 10],
    ["One slow breath in, and a long breath out. Back to class, gently.", "एक धीमी सांस अंदर, और लंबी सांस बाहर। अब आराम से क्लास में।", 8]] },
};
let gTimer = null, gKind = null, gNext = null;
function runGuide(kind) {
  stopSpeaking(); rec?.abort(); closeSheet();
  const g = GUIDES[kind], hi = S.lang === "hi" ? 1 : 0;
  gKind = kind; $("#guide").hidden = false;
  $("#gTitle").textContent = g.title[hi];
  $("#gDots").innerHTML = g.steps.map(() => "<i></i>").join("");
  let i = -1, left = 0;
  gNext = () => {
    if (++i >= g.steps.length) return endGuide();
    const step = g.steps[i], text = step[hi];
    left = step[2];
    $("#gText").textContent = text; $("#gCount").textContent = left;
    $("#gText").classList.remove("swap"); void $("#gText").offsetWidth; $("#gText").classList.add("swap");
    $$("#gDots i").forEach((d, k) => d.className = k < i ? "done" : k === i ? "on" : "");
    navigator.vibrate?.(30);
    speak(text, hi ? "hi" : "en");
  };
  gNext(); $("#gNext").focus();
  clearInterval(gTimer);
  gTimer = setInterval(() => { left--; $("#gCount").textContent = Math.max(left, 0); if (left <= 0) gNext(); }, 1000);
}
function endGuide() {
  clearInterval(gTimer); stopSpeaking(); $("#guide").hidden = true;
  api("/api/activity", { kind: gKind }).catch(() => {});
  openMood(talkStarted ? session : null);
}
$("#gNext").onclick = () => gNext?.();
$("#gStop").onclick = endGuide;

/* ---------- sleep ---------- */
const SLEEP = [[4, "≤4"], [5, "5"], [6, "6"], [7, "7"], [8, "8"], [9, "9+"]];
function renderSleep(d) {
  $$("[data-sleep-row]").forEach(r => r.innerHTML = SLEEP.map(([v, l]) =>
    `<button data-hours="${v}" class="${d.today === v ? "on" : ""}" aria-pressed="${d.today === v}" aria-label="${l} hours">${l}<small>h</small></button>`).join(""));
  $("#sleepHome").hidden = d.today != null || new Date().getHours() >= 14;
  const label = d.today === 9 ? "9+" : d.today === 4 ? "4 or less" : d.today;
  $("#sleepQ").textContent = d.today ? `Last night: ${label} hours. Tap to change.` : "How many hours did you sleep last night?";
  $("#sleepWeek").innerHTML = d.week.map(w => `<div><i class="${w.hours && w.hours < 6 ? "low" : ""}" style="height:${w.hours ? Math.round(w.hours / 9 * 100) : 0}%"></i><span>${w.day}</span></div>`).join("");
  $("#sleepInsight").textContent = d.insight;
}
const loadSleep = () => api("/api/sleep").then(renderSleep).catch(() => {});
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-hours]");
  if (!b) return;
  try { renderSleep(await api("/api/sleep", { hours: +b.dataset.hours })); toast("Sleep saved 🌙"); } catch (x) { toast(x.message); }
});

/* ---------- weekly reflection ---------- */
const HELPED = { breathing: "Breathing", talking: "Talking it out", grounding: "Grounding", relaxing: "Relaxing", stretching: "Stretching",
  sleep: "Good sleep", colleague: "A colleague", family: "Family", walk: "A walk", prayer: "Prayer" };
const GOALS = ["Take one free period just for me", "Leave school by 5 pm twice", "Reply to parents only 4 to 6 pm", "Sleep 30 minutes earlier", "Talk to one colleague I trust"];
const loadReflection = () => api("/api/reflection").then(renderReflection).catch(() => {});
function renderReflection(r) {
  const helped = new Set(r.saved?.helped || []), el = $("#reflectCard");
  el.classList.toggle("due", r.reflect_day && !r.saved);
  el.innerHTML = `<div class="row between"><h2>Your week in review</h2>${r.reflect_day && !r.saved ? `<span class="tag">Time to reflect</span>` : ""}</div>
    ${r.last_goal ? `<p class="lastgoal"><svg class="i"><use href="#i-flag"/></svg><span>Last week's goal: <b>${esc(r.last_goal)}</b>. However it went, you showed up.</span></p>` : ""}
    <ul class="lines">${r.summary.lines.map(l => `<li>${esc(l)}</li>`).join("")}</ul>
    <p class="label">What helped this week?</p>
    <div class="chips wrap">${Object.entries(HELPED).map(([k, l]) => `<button class="chip ${helped.has(k) ? "on" : ""}" data-helped="${k}" aria-pressed="${helped.has(k)}">${l}</button>`).join("")}</div>
    <label class="label" for="goal">One small goal for next week</label>
    <input class="field" id="goal" maxlength="160" placeholder="e.g. Leave by 5 pm on Thursday" value="${esc(r.saved?.goal || "")}">
    <div class="chips wrap goals">${GOALS.map(g => `<button class="chip" data-goal="${esc(g)}">${esc(g)}</button>`).join("")}</div>
    <button class="btn block" id="saveReflect"><span class="bi" data-hi="सेव करें">${r.saved ? "Update my reflection" : "Save my reflection"}</span></button>`;
  el.querySelectorAll("[data-helped]").forEach(b => b.onclick = () => { const on = b.classList.toggle("on"); b.setAttribute("aria-pressed", on); });
  el.querySelectorAll("[data-goal]").forEach(b => b.onclick = () => { el.querySelector("#goal").value = b.dataset.goal; });
  el.querySelector("#saveReflect").onclick = async () => {
    try {
      const d = await api("/api/reflection", { helped: [...el.querySelectorAll("[data-helped].on")].map(b => b.dataset.helped), goal: el.querySelector("#goal").value }, "PUT");
      if (d.crisis) return showCrisis();
      toast("Reflection saved. Be proud of this week 🌱"); loadReflection();
    } catch (x) { toast(x.message); }
  };
}

/* ---------- smart breaks ---------- */
let WL = null;
const toMin = t => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
function updateFreeNow() {
  const el = $("#freeNow"), d = new Date(), wd = (d.getDay() + 6) % 7, mins = d.getHours() * 60 + d.getMinutes();
  const row = WL?.timetable && wd < 6 ? WL.timetable.days[TT_DAYS[wd]] : null;
  let msg = null;
  if (row && row.some(Boolean) && WL.times) {
    for (let p = 0; p < row.length && !msg; p++) {
      if (row[p]) continue;
      const [a, b] = WL.times[p].map(toMin);
      if (mins >= a && mins < b) msg = S.lang === "hi" ? `पीरियड ${p + 1} अभी खाली है, ${WL.times[p][1]} तक। 1 मिनट अपने लिए?` : `Period ${p + 1} is free now, until ${WL.times[p][1]}. 1 minute for you?`;
      else if (a > mins && a - mins <= 60) msg = S.lang === "hi" ? `पीरियड ${p + 1} ${WL.times[p][0]} पर खाली है। 1 मिनट अपने लिए रखिए।` : `Period ${p + 1} is free at ${WL.times[p][0]}. Save 1 minute for yourself.`;
    }
  }
  el.hidden = !msg;
  if (msg) el.innerHTML = `<svg class="i"><use href="#i-leaf"/></svg><span>${msg}</span>
    <div class="row nowrap"><button class="chip" data-breathe="60">Breathe</button><button class="chip" data-guide="stretch">Stretch</button></div>`;
}
setInterval(updateFreeNow, 60000);
async function downloadBreaks() {
  const r = await fetch("/api/breaks.ics", { headers: headers() });
  if (!r.ok) return toast((await r.json().catch(() => ({}))).detail || "Couldn't make the calendar.");
  const url = URL.createObjectURL(await r.blob()), a = Object.assign(document.createElement("a"), { href: url, download: "free-period-breaks.ics" });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 2000);
  toast("Open the file to add reminders to your calendar 📅");
}

/* ---------- Together: anonymous peer wall ---------- */
const ago = iso => { const m = Math.round((Date.now() - new Date(iso)) / 60000); return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`; };
function renderComposer() {
  const el = $("#composer");
  if (!ACCOUNT) {
    el.innerHTML = `<p class="muted" style="margin:0 0 12px">Reading is open to everyone. To post, create a free account. You'll still appear anonymously.</p>
      <div class="actions"><button class="btn" data-auth="signup"><span class="bi" data-hi="खाता बनाएं">Create account</span></button><button class="btn soft" data-auth="login"><span class="bi" data-hi="लॉग इन">Log in</span></button></div>`;
    el.querySelectorAll("[data-auth]").forEach(b => b.onclick = () => openAuth(b.dataset.auth));
    return;
  }
  el.innerHTML = `<label class="label" for="postText">Share anonymously</label>
    <textarea class="field" id="postText" maxlength="280" placeholder="What's heavy today, or what helped you?"></textarea>
    <div class="row between"><span class="muted small" id="postCount">0 / 280</span><button class="btn" id="postBtn"><span class="bi" data-hi="पोस्ट करें">Post</span></button></div>
    <div id="postMsg"></div>`;
  const t = el.querySelector("#postText");
  t.oninput = () => { el.querySelector("#postCount").textContent = `${t.value.length} / 280`; };
  el.querySelector("#postBtn").onclick = async () => {
    const msg = el.querySelector("#postMsg"); msg.innerHTML = "";
    try {
      const d = await api("/api/wall", { text: t.value });
      if (d.crisis) return showCrisis();
      if (d.amber) { msg.innerHTML = `<div class="amber"><b>${esc(d.message)}</b><a class="btn green" href="tel:14416"><svg class="i"><use href="#i-phone"/></svg>Talk to Tele MANAS 14416</a></div>`; return; }
      if (!d.posted) { msg.innerHTML = `<p class="err">${esc(d.message)}</p>`; return; }
      t.value = ""; t.oninput(); toast("Shared. Thank you for being honest 🌱"); loadWall();
    } catch (x) { msg.innerHTML = `<p class="err">${esc(x.message)}</p>`; }
  };
}
async function loadWall() {
  renderComposer();
  let posts;
  try { posts = await api("/api/wall"); } catch { return; }
  $("#wallList").innerHTML = posts.length ? posts.map(p => `<article class="post" data-id="${p.id}">
      <p>${esc(p.text)}</p>
      <div class="row between nowrap"><span class="muted small">${ago(p.created)}${p.mine ? " · your post" : ""}</span>
        <div class="row nowrap">
          <button class="react ${p.reacted.includes("metoo") ? "on" : ""}" data-react="metoo" aria-pressed="${p.reacted.includes("metoo")}">🤝 Me too${p.counts.metoo ? ` <b>${p.counts.metoo}</b>` : ""}</button>
          <button class="react ${p.reacted.includes("strength") ? "on" : ""}" data-react="strength" aria-pressed="${p.reacted.includes("strength")}" aria-label="Sending strength">💪${p.counts.strength ? ` <b>${p.counts.strength}</b>` : ""}</button>
          ${p.mine ? `<button class="react" data-del aria-label="Delete my post">Delete</button>`
                   : `<button class="react flag" data-report aria-label="Report this post" ${p.reported ? "disabled" : ""}><svg class="i"><use href="#i-flag"/></svg></button>`}
        </div></div></article>`).join("")
    : `<p class="muted center">No posts yet. Be the first to share something honest or kind.</p>`;
  $$("#wallList .post").forEach(a => {
    const id = a.dataset.id;
    a.querySelectorAll("[data-react]").forEach(b => b.onclick = () => api(`/api/wall/${id}/react/${b.dataset.react}`, {}).then(loadWall).catch(x => toast(x.message)));
    a.querySelector("[data-report]")?.addEventListener("click", async () => {
      if (!confirm("Report this post as unkind or unsafe? Posts reported by 3 people are hidden.")) return;
      await api(`/api/wall/${id}/report`, {}).catch(() => {}); toast("Thank you. We've noted your report."); loadWall();
    });
    a.querySelector("[data-del]")?.addEventListener("click", async () => {
      if (!confirm("Delete your post? This cannot be undone.")) return;
      await api(`/api/wall/${id}`, null, "DELETE").catch(() => {}); loadWall();
    });
  });
}

/* ---------- settings ---------- */
const AI_NAME = { anthropic: "Claude (Anthropic)", openai: "OpenAI", ollama: "Local AI (Ollama)", demo: "Built-in guide (demo mode, no AI key)" };
let installPrompt = null;
addEventListener("beforeinstallprompt", e => { e.preventDefault(); installPrompt = e; });

function openSettings() {
  const lang = S.lang, vs = voices.filter(v => v.lang.toLowerCase().startsWith(lang === "hi" ? "hi" : "en"));
  sheet(`<h2>Settings</h2>
    <div class="setting"><label for="sName">Your name</label><input class="field" id="sName" value="${esc(S.name || "")}" placeholder="e.g. Priya" maxlength="40"></div>
    <div class="setting"><label>Language</label><div class="seg"><button data-lang="en">English</button><button data-lang="hi">हिन्दी</button></div></div>
    <div class="setting"><label for="sVoice">Voice (${lang === "hi" ? "Hindi" : "English"})</label>
      <select class="field" id="sVoice">${CONFIG.tts ? `<option value="ai">AI natural voice</option>` : ""}<option value="">Best available</option>
      ${vs.map(v => `<option value="${esc(v.voiceURI)}">${esc(v.name)}</option>`).join("")}</select>
      <div class="row" style="margin-top:10px;flex-wrap:nowrap"><span class="muted small">Slower</span><input type="range" id="sRate" min="0.7" max="1.2" step="0.05" value="${S.rate}" style="flex:1" aria-label="Speaking speed"><span class="muted small">Faster</span></div>
      <button class="btn soft block" id="sTest" style="margin-top:8px"><svg class="i"><use href="#i-speaker"/></svg><span class="bi" data-hi="आवाज़ सुनें">Test voice</span></button></div>
    <div class="setting"><label for="sTheme">Appearance</label><select class="field" id="sTheme"><option value="auto">Match my phone</option><option value="light">Light</option><option value="dark">Dark</option></select></div>
    <div class="setting"><label for="sRemind">Daily reminder (Mon–Sat)</label>
      <div class="row" style="flex-wrap:nowrap"><input class="field" type="time" id="sRemind" value="${S.remind}" style="flex:1"><a class="btn soft" id="sIcs" href="#"><svg class="i"><use href="#i-cal"/></svg><span class="bi" data-hi="कैलेंडर में जोड़ें">Add to calendar</span></a></div></div>
    ${installPrompt ? `<div class="setting"><button class="btn block" id="sInstall"><span class="bi" data-hi="इस फ़ोन पर इंस्टॉल करें">Install Free Period on this phone</span></button></div>` : ""}
    <div class="setting"><label>Replies powered by</label><p class="muted" style="margin:0">${AI_NAME[CONFIG.ai]}</p></div>
    <div class="setting"><label>Your data</label><p class="muted small" style="margin:0 0 8px">${ACCOUNT ? "Signed in as " + esc(ACCOUNT.email) + ". Deleting also removes your account." : "No account. Your journal is linked to this browser only."} Only you can see it.</p>
      <button class="btn ghost block" id="sDelete" style="color:var(--danger)"><span class="bi" data-hi="मेरा सारा डेटा मिटाएं">Delete all my data</span></button></div>
    <button class="btn block" data-close><span class="bi" data-hi="हो गया">Done</span></button>`, root => {
    syncLang();
    root.querySelector("#sVoice").value = S.voice[lang] ?? "";
    root.querySelector("#sTheme").value = S.theme;
    root.querySelector("#sName").oninput = e => { S.name = e.target.value.trim(); saveS(); greet(); };
    root.querySelector("#sVoice").onchange = e => { S.voice[lang] = e.target.value; saveS(); };
    root.querySelector("#sRate").oninput = e => { S.rate = +e.target.value; saveS(); };
    root.querySelector("#sTest").onclick = () => speak(lang === "hi" ? "नमस्ते। मैं आपका फ़्री पीरियड हूँ।" : "Hello. This is your free period.", lang);
    root.querySelector("#sTheme").onchange = e => { S.theme = e.target.value; saveS(); applyTheme(); };
    root.querySelector("#sRemind").onchange = e => { S.remind = e.target.value; saveS(); };
    root.querySelector("#sIcs").onclick = e => { e.preventDefault(); location.href = "/api/reminder.ics?time=" + encodeURIComponent(S.remind); };
    root.querySelector("#sInstall")?.addEventListener("click", async () => { await installPrompt.prompt(); installPrompt = null; closeSheet(); });
    root.querySelector("#sDelete").onclick = async () => {
      if (!confirm(`Delete all your conversations, moods, timetable and saved work${ACCOUNT ? ", and your account" : ""}? This cannot be undone.`)) return;
      await api("/api/me", null, "DELETE");
      localStorage.clear(); location.reload();
    };
  });
}

/* ---------- onboarding ---------- */
const ILLUS = `<svg class="illus" viewBox="0 0 280 180" aria-hidden="true">
  <defs><linearGradient id="og" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--teal2)"/><stop offset="1" style="stop-color:var(--sage)"/></linearGradient></defs>
  <circle cx="140" cy="84" r="62" fill="url(#og)" opacity=".9"/><circle cx="140" cy="84" r="80" style="fill:none;stroke:var(--sage);stroke-width:2" opacity=".35"/>
  <path d="M112 112c0-34 20-54 52-58-4 32-20 54-52 58z" fill="#fff" opacity=".9"/><path d="M112 112l26-26" style="stroke:var(--teal);stroke-width:3"/>
  <path d="M20 158c30-14 60-14 100 0s70 14 100 0 40-10 40-10" style="fill:none;stroke:var(--teal);stroke-width:4;stroke-linecap:round" opacity=".6"/>
  <path d="M40 172c30-10 60-10 90 0s60 10 90 0" style="fill:none;stroke:var(--sage);stroke-width:4;stroke-linecap:round" opacity=".4"/></svg>`;
function onboard(step = 0) {
  $("#onboard").hidden = false;
  const dots = `<div class="dots">${[0, 1, 2].map(i => `<i class="${i === step ? "on" : ""}"></i>`).join("")}</div>`;
  const steps = [
    `${ILLUS}<h1>Your free period,<br>any time.</h1><p>A calm space to talk through a hard day, and a helper that turns your voice notes into remarks, parent messages and lesson plans.</p>${dots}<button class="btn block" id="obNext"><span class="bi" data-hi="शुरू करें">Get started</span></button>`,
    `<h1>What should I call you?</h1><input class="field" id="obName" placeholder="Your first name" maxlength="40" value="${esc(S.name || "")}" autocomplete="given-name">
     <p>Which language feels most natural?</p><div class="row"><button class="chip" data-lang="en" style="flex:1;justify-content:center">English</button><button class="chip" data-lang="hi" style="flex:1;justify-content:center">हिन्दी</button></div>
     ${dots}<button class="btn block" id="obNext"><span class="bi" data-hi="आगे बढ़ें">Continue</span></button>`,
    `<h1>A few promises</h1><div class="points">
       <div><svg class="i" style="color:var(--sageInk)"><use href="#i-leaf"/></svg><span>Only you can see your journal. Never your school. No account needed; you can create one later in About.</span></div>
       <div><svg class="i" style="color:var(--teal)"><use href="#i-mic"/></svg><span>Speak in Hindi or English, or type. Replies are read aloud.</span></div>
       <div><svg class="i" style="color:var(--danger)"><use href="#i-phone"/></svg><span>If you ever feel unsafe, Tele MANAS 14416 is one tap away. Free, 24×7.</span></div></div>
     <label class="small muted" for="obRemind">Remind me on school days at</label>
     <div class="row" style="flex-wrap:nowrap"><input class="field" type="time" id="obRemind" value="${S.remind}" style="flex:1"><a class="btn soft" id="obIcs" href="#"><svg class="i"><use href="#i-cal"/></svg><span class="bi" data-hi="जोड़ें">Add</span></a></div>
     ${dots}<button class="btn block" id="obNext"><span class="bi" data-hi="शुरू">Start</span></button>`,
  ];
  $("#obStep").innerHTML = steps[step];
  $("#obStep").style.animation = "none"; void $("#obStep").offsetWidth; $("#obStep").style.animation = "";
  syncLang();
  const name = $("#obName"), remind = $("#obRemind");
  if (remind) {
    remind.onchange = () => { S.remind = remind.value; saveS(); };
    $("#obIcs").onclick = e => { e.preventDefault(); location.href = "/api/reminder.ics?time=" + encodeURIComponent(S.remind); };
  }
  $("#obNext").onclick = () => {
    if (name) { S.name = name.value.trim(); saveS(); }
    if (step < 2) return onboard(step + 1);
    S.onboarded = true; saveS(); $("#onboard").hidden = true; greet(); go("home");
  };
  (name || $("#obNext")).focus();
}

/* ---------- offline & PWA ---------- */
const syncOnline = () => { $("#offline").hidden = navigator.onLine; };
addEventListener("online", syncOnline); addEventListener("offline", syncOnline);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

/* ---------- start ---------- */
(async function init() {
  applyTheme(); syncOnline(); greet(); syncLang();
  CONFIG = await api("/api/config").catch(() => CONFIG);
  if (TOKEN) ACCOUNT = (await api("/api/account").catch(() => ({}))).account || null;
  if (TOKEN && !ACCOUNT) { TOKEN = null; store.set("token", null); }
  renderAccount(); loadSleep(); loadWorkload();
  if (CONFIG.tts) for (const l of ["en", "hi"]) if (!(l in S.voice)) S.voice[l] = "ai";
  $("#aiName").textContent = "Replies powered by: " + AI_NAME[CONFIG.ai];
  setMode("reset");
  if (!S.onboarded) onboard(); else go("home");
})();
