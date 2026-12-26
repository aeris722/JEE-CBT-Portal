import "@fontsource-variable/inter";
import { animateSystem } from "./docs/solar.js";
import {
  createIcons,
  LayoutDashboard,
  BookOpen,
  ChartNoAxesCombined,
  History,
  Bookmark,
  Settings2,
  LogOut,
  ArrowRight,
  Plus,
  Timer,
  ChevronRight,
  Check,
  ArrowUpRight,
  TrendingUp,
  Target,
  CalendarDays,
  Activity,
  Sparkles,
  Atom,
  FlaskConical,
  Sigma,
  LockKeyhole,
  X,
  ChevronLeft,
  ChevronDown,
  Clock3,
  Play,
  ChartColumn,
  GraduationCap,
  CircleCheck,
  RefreshCcw,
  Menu,
  Eye,
  EyeOff,
  ZoomIn,
  ZoomOut,
  UserRound,
  ArrowLeft,
  CheckCheck,
  Info,
  NotebookPen,
  BarChart3,
  Cloud,
  ClipboardList,
  ShieldCheck,
  Orbit,
} from "lucide";
const icons = () =>
  createIcons({
    icons: {
      LayoutDashboard,
      BookOpen,
      ChartNoAxesCombined,
      History,
      Bookmark,
      Settings2,
      LogOut,
      ArrowRight,
      Plus,
      Timer,
      ChevronRight,
      Check,
      ArrowUpRight,
      TrendingUp,
      Target,
      CalendarDays,
      Activity,
      Sparkles,
      Atom,
      FlaskConical,
      Sigma,
      LockKeyhole,
      X,
      ChevronLeft,
      ChevronDown,
      Clock3,
      Play,
      ChartColumn,
      GraduationCap,
      CircleCheck,
      RefreshCcw,
      Menu,
      Eye,
      EyeOff,
      ZoomIn,
      ZoomOut,
      UserRound,
      ArrowLeft,
      CheckCheck,
      Info,
      NotebookPen,
      BarChart3,
      Cloud,
      ClipboardList,
      ShieldCheck,
      Orbit,
    },
  });
const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)],
  root = $("#root"),
  box = $("dialog");
const esc = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const icon = (n, size = 18) =>
  `<i data-lucide="${n}" width="${size}" height="${size}"></i>`;
const sub = ["Physics", "Chemistry", "Mathematics"],
  modes = ["Main", "Advanced"],
  colors = ["#5650e8", "#069575", "#e28b2e", "#3a8edb"],
  sym = ["atom", "flask-conical", "sigma"];
const sum = (rs, fn = (x) => x) => rs.reduce((acc, x) => acc + fn(x), 0),
  mean = (rs) => (rs.length ? sum(rs) / rs.length : 0);
const round = (n) => Math.round(n * 10) / 10,
  pm = (n) => (n > 0 ? "+" + n : String(n)),
  pct = (n, d) => (d ? round((n * 100) / d) + "%" : "—");
const fmt = (sec) =>
  [Math.floor(sec / 60), Math.floor(sec % 60)]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");
const date = (x, year = false) =>
  new Date(
    typeof x === "number" ? 1000 * x : x + "T12:00:00",
  ).toLocaleDateString("en-GB", {
    month: "short",
    day: "numeric",
    ...(year ? { year: "numeric" } : {}),
  });
const opts = (arr, v) =>
  arr
    .map((i) => {
      let [key, label] = Array.isArray(i) ? i : [i, i];
      return `<option value="${esc(key)}" ${key === v ? "selected" : ""}>${esc(label)}</option>`;
    })
    .join("");
const btn = (label, id, cls = "", ico = "") =>
  `<button type="button" data-do="${id}" class="${cls}">${ico ? icon(ico) : ""}${label}</button>`;
const brand =
  '<span class="brand"><img width="36" src="/static/logo.svg" alt="">Lakshya <small>JEE</small></span>';
const footer =
  '<footer>Unofficial practice workspace <span>·</span> Developer: <a href="https://github.com/aeris722" target="_blank" rel="noreferrer">@aeris722</a></footer>';
let home,
  view = "overview",
  exam = "Main",
  active = null,
  notice,
  prepared,
  cache = {},
  customDefaults = {},
  config;
function toast(s) {
  if (box.open) {
    let el =
      box.querySelector("[role=status]") ||
      box.appendChild(document.createElement("p"));
    el.setAttribute("role", "status");
    el.className = "red";
    el.textContent = s;
    return;
  }
  clearTimeout(notice);
  $("#toast").textContent = s;
  $("#toast").classList.add("visible");
  notice = setTimeout(() => $("#toast").classList.remove("visible"), 4600);
}
function modal(content, cls = "") {
  box.className = cls;
  box.innerHTML = btn(icon("x"), "close", "close") + content;
  if (!box.open) box.showModal();
  box.scrollTop = 0;
  icons();
}
async function api(path, body) {
  const r = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Orbit": "1" },
          body: JSON.stringify(body),
        },
  );
  const j = await r.json().catch(() => ({ error: "Server unavailable" }));
  if (!r.ok) {
    let e = new Error(j.error || "Request failed");
    e.status = r.status;
    throw e;
  }
  return j;
}
let stopSystem, pendingPicture;
function login(register = false, invitation = "") {
  stopSystem?.();
  box.close();
  root.innerHTML = `<div class="login"><section>${brand}<div class="welcome"><div class="eyebrow">JEE MAIN & ADVANCED</div><h1>Make every<br>attempt <em>count.</em></h1><p>Practise timed papers, track your progress and turn mistakes into your next study plan.</p></div>
  <canvas class="sky" aria-label="Solar system and the gravitational field around the Sun"></canvas></section>
  <main><form id="login"><span class="badge">${icon("lock-keyhole", 15)} Private workspace</span>
  <h2>${register ? "Set up your account" : "Welcome back"}</h2>
  <p>${register ? "Use the invitation issued for your Gmail." : "Sign in to your practice dashboard."}</p>
  ${config.google && !register ? btn("Continue with Google", "google", "full") + '<small class="center">or use your access code</small>' : ""}
  <label>${register ? "Gmail address" : "Email address"}<input type="email" name="email" required autocomplete="username" placeholder="you@gmail.com"></label>
  ${register ? `<label ${invitation ? "hidden" : ""}>One-time invitation<input type="password" name="invite" autocomplete="off" required placeholder="Invitation from the owner"></label>` : ""}
  <label>${register ? "Choose a private access code" : "Private access code"}<input type="password" name="password" required ${register ? 'minlength="12" maxlength="128" autocomplete="new-password" placeholder="At least 12 characters"' : 'autocomplete="current-password" placeholder="Enter your access code"'}></label>
  ${register ? `<div class="joinTools">${btn("Generate private code", "generateCode", "bare accent")}${btn("Show code", "showCode", "bare")}</div><small>Save your own code for later sign-ins. Use at least 12 characters.</small>` : ""}
  <button class="primary full">${register ? "Create account" : "Sign in"} ${icon("arrow-right")}</button>
  <div class="join">${register ? "Already registered?" : "Have an invitation?"} ${btn(register ? "Sign in" : "Create account", register ? "signin" : "register", "bare accent")}</div>
  <small class="center">${register ? "Never use your Gmail password." : "Owners sign in with their special private code."}</small></form>${footer}</main></div>`;
  icons();
  if (invitation) $("#login [name=invite]").value = invitation;
  stopSystem = animateSystem($(".sky"));
}
const links = {
  overview: ["Overview", "layout-dashboard"],
  papers: ["Test papers", "book-open"],
  practice: ["Custom practice", "settings-2"],
  analytics: ["Analytics", "chart-no-axes-combined"],
  history: ["Attempts", "history"],
  saved: ["Mistake book", "bookmark"],
  settings: ["Settings", "user-round"],
};
const paper = (id) => home.papers.find((p) => p.id === id);
const series = () =>
  home.papers
    .filter((p) => p.exam === exam && home.history[p.id])
    .reverse()
    .map((p) => ({ ...p, ...home.history[p.id] }));
const done = () => home.attempts.filter((a) => a.finish);
const initials = () =>
  esc((home.prefs.name || home.email).slice(0, 2).toUpperCase());
const switcher = () =>
  `<div class="seg">${modes.map((m) => btn("JEE " + m, "exam:" + m, m === exam ? "on" : "")).join("")}</div>`;
function avatar() {
  return home.prefs.picture
    ? `<img class="avatar" alt="Profile" src="${esc(home.prefs.picture)}">`
    : `<span class="avatar">${initials()}</span>`;
}
function geminiField() {
  return `<div class="geminiField">
   <div class="row"><label for="geminiKey">Gemini API key</label><a href="https://aistudio.google.com/apikey" rel="noreferrer" target="_blank">Get a key ${icon("arrow-up-right", 14)}</a></div>
   <div class="keyInput"><input id="geminiKey" type="password" name="apiKey" spellcheck="false" autocomplete="off" autocapitalize="none" required maxlength="512" placeholder="${home.hasGeminiKey ? "Paste a replacement key" : "Paste your Google AI Studio key"}">
   <button aria-label="Show API key" type="button" class="bare" data-do="revealKey">${icon("eye")}</button></div>
  </div>`;
}
function validateGeminiKey(value) {
  const key = value.trim();
  if (!/^(?:AIza[A-Za-z0-9_-]{35}|AQ[A-Za-z0-9._-]{30,510})$/.test(key))
    throw Error("Enter a valid Gemini API key from Google AI Studio.");
  return key;
}
async function updateGeminiKey(change) {
  const result = await api("gemini-key", { account: home.email, ...change });
  home.hasGeminiKey = result.hasGeminiKey;
}
const ownerPreview = location.hostname.endsWith(".preview.chatgpt.site");
function memberList() {
  if (!home.owner || !home.members?.length) return "";
  return `<section class="card"><h3>Learner access</h3><p>Pausing access signs a learner out on all devices. Their work is kept for when you restore access.</p>
 ${rowsTable(
   ["Learner", "Access", ""],
   home.members.map((member, index) => {
     const op =
       member.status === "Invited"
         ? "cancel"
         : member.status === "Paused"
           ? "resume"
           : "pause";
     const label =
       op === "cancel"
         ? "Cancel invitation"
         : op === "pause"
           ? "Pause access"
           : "Restore access";
     return [
       esc(member.email),
       esc(member.status) +
         (member.expires
           ? "<small>Expires " +
             esc(new Date(member.expires * 1000).toLocaleString()) +
             "</small>"
           : ""),
       btn(label, "manage:" + op + ":" + index, "light"),
     ];
   }),
 )}</section>`;
}
function settings() {
  pendingPicture = undefined;
  return (
    title(
      "Settings",
      "Your profile and progress sync when you sign in on another device.",
    ) +
    `<div class="pair settings">
 <form id="account" class="card"><h3>${icon("user-round")} Profile</h3>
 <div class="profileInfo"><div id="pic">${avatar()}</div><div><b>${esc(home.email)}</b><small>${home.owner ? "Owner · special access code" : "Invited member"}</small></div></div>
 <label>Profile picture<input id="avatarFile" type="file" accept="image/jpeg,image/png,image/webp"></label>
 ${btn("Remove picture", "removePic", "bare accent")}
 <label>Display name<input name="name" maxlength="55" placeholder="Practice candidate" value="${esc(home.prefs.name)}"></label>
 <button class="primary full">Save profile</button></form>
 <div class="stack"><form id="keySettings" class="card">
 <div class="row"><h3><span class="geminiStar">✦</span>Google Gemini</h3><span class="keyState ${home.hasGeminiKey ? "ready" : ""}">${home.hasGeminiKey ? "Key saved" : "Optional"}</span></div>
 <p>Balance a practice set or get feedback on a report. Review each request before sharing your performance with Gemini.</p>
 ${geminiField()}
 <small>${icon("lock-keyhole", 13)} Saved keys are encrypted and available on your account across devices. You can replace or remove yours here.</small>
 <div class="actions"><button class="primary">${home.hasGeminiKey ? "Replace key" : "Save key"}</button>${home.hasGeminiKey ? btn("Remove key", "clearKey") : ""}</div></form>
 <section class="card"><h3>${icon("info")} About Lakshya</h3>
 <p>Independent JEE Main and Advanced practice. This simulator is unaffiliated with NTA, the IITs or ALLEN. Your original scores and practice attempts stay separate.</p>
 <p>Developer contact · <a href="https://github.com/aeris722" target="_blank" rel="noreferrer">@aeris722 on GitHub ${icon("arrow-up-right", 14)}</a></p></section></div></div>
 ${
   home.owner
     ? `<form class="card" id="invite"><h3>${icon("shield-check")} Invite a learner</h3><p>Each invitation works once for the specified Gmail and expires after 24 hours. Invite only people authorized to use the papers. Your score history stays private.</p>
 <p>${ownerPreview ? "Only you can open this Cloud preview. Learners need an invitation created on the shared host." : "Share the one-time invitation privately. Learners choose their own sign-in code. Never share your owner code."}</p>
 <label>Gmail address<input type="email" required name="email" placeholder="learner@gmail.com"></label>
 <div class="actions"><button class="primary">Create invitation</button></div></form>${memberList()}`
     : ""
 }`
  );
}
async function readPicture(file) {
  if (!file) return;
  if (
    !["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
    file.size > 5000000
  )
    throw Error("Choose a JPG, PNG or WebP up to 5 MB.");
  const source = await createImageBitmap(file);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 192;
  const size = Math.min(source.width, source.height);
  canvas
    .getContext("2d")
    .drawImage(
      source,
      (source.width - size) / 2,
      (source.height - size) / 2,
      size,
      size,
      0,
      0,
      192,
      192,
    );
  source.close();
  pendingPicture = canvas.toDataURL("image/jpeg", 0.88);
  $("#pic").innerHTML =
    `<img class="avatar" alt="New profile preview" src="${pendingPicture}">`;
}

function frame(markup) {
  stopSystem?.();
  stopSystem = undefined;
  root.innerHTML = `<div class="app"><aside>${brand}${btn(icon("x"), "menu", "mobile close")}<nav>${Object.entries(
    links,
  )
    .map(([id, [label, i]]) => btn(label, id, view === id ? "current" : "", i))
    .join("")}</nav>
 <div class="identity">${avatar()}<div><b>${esc(home.prefs.name || "My account")}</b><small title="${esc(home.email)}">${esc(home.email)}</small></div>${btn('<span class="sr">Sign out</span>', "logout", "bare", "log-out")}</div></aside>
 <main class="desk"><header class="top">${btn(icon("menu"), "menu", "bare mobile")}<div class="crumb">Workspace ${icon("chevron-right", 14)} <b>${links[view]?.[0] || "Attempt report"}</b></div>${btn("New practice", "practice", "primary", "plus")}</header>
 <div class="content">${markup}${footer}</div></main></div>`;
  icons();
}
function title(name, subtitle, extra = "") {
  return `<div class="title row"><div><h1>${name}</h1><p>${subtitle}</p></div>${extra}</div>`;
}
function chart(rows, bySubject = false) {
  if (!rows.length)
    return '<p class="empty">Complete a full paper to see your score trend.</p>';
  let W = 660,
    H = 238,
    left = 40,
    x = (i) =>
      left +
      (W - left - 28) * (rows.length === 1 ? 0.5 : i / (rows.length - 1));
  const raw = !bySubject && exam === "Main",
    max = raw ? 300 : 100,
    y = (v) => H - 38 - ((H - 60) * v) / max;
  const datasets = bySubject
    ? sub.map((s, k) =>
        rows.map((row) => round((row.subjects[k] * 300) / row.maximum)),
      )
    : [
        rows.map((row) =>
          raw ? row.score : round((row.score * 100) / row.maximum),
        ),
      ];
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Chronological scores">
 <defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#6f62f6" stop-opacity=".21"/><stop offset="1" stop-color="#6f62f6" stop-opacity="0"/></linearGradient></defs>
 ${[0, 1, 2, 3, 4].map((j) => `<path d="M${left} ${y((j * max) / 4)}H${W - 18}" stroke="#e4e6ef" stroke-dasharray="4 4"/><text x="29" y="${y((j * max) / 4) + 4}" text-anchor="end">${(max * j) / 4}${raw ? "" : "%"}</text>`).join("")}
 ${datasets
   .map((vs, k) => {
     let path = vs.map((v, i) => (i ? "L" : "M") + x(i) + " " + y(v)).join(" ");
     return (
       (!bySubject
         ? `<path d="${path} V${y(0)} H${x(0)} Z" fill="url(#area)"/>`
         : "") +
       `<path d="${path}" stroke="${colors[k]}" stroke-width="3" stroke-linejoin="round" fill="none"/>` +
       vs
         .map(
           (v, i) =>
             `<g><circle cx="${x(i)}" cy="${y(v)}" r="4.5" fill="white" stroke="${colors[k]}" stroke-width="2.5"/>${!bySubject ? `<text class="point" text-anchor="middle" x="${x(i)}" y="${y(v) - 12}">${v}${raw ? "" : "%"}</text>` : ""}<title>${date(rows[i].date)} · ${bySubject ? sub[k] : "Score"} · ${v}${raw ? "" : "%"}</title></g>`,
         )
         .join("")
     );
   })
   .join("")}
 ${rows.map((r, i) => `<text x="${x(i)}" y="${H - 10}" text-anchor="middle">${date(r.date)}</text>`).join("")}</svg>${bySubject ? sub.map((s, i) => `<span class="legend" style="--c:${colors[i]}">${s}</span>`).join("") : ""}`;
}
const metrics = (items) =>
  '<div class="metrics">' +
  items
    .map(
      ([i, title, val, note], n) =>
        `<div class="card metric"><div><span class="tile" style="--c:${colors[n % 4]}">${icon(i, 19)}</span>${title}</div><strong>${val}</strong><small>${note}</small></div>`,
    )
    .join("") +
  "</div>";
const rowsTable = (heads, rows) =>
  `<div class="scroll"><table><thead><tr>${heads.map((h) => "<th>" + h + "</th>").join("")}</tr></thead><tbody>${rows.map((r) => "<tr>" + r.map((v) => "<td>" + v + "</td>").join("") + "</tr>").join("")}</tbody></table></div>`;
const attemptName = (a) =>
  a.name + (a.subject === "All" ? "" : " · " + a.subject);
function focus(rows) {
  if (!rows.length)
    return (
      '<div class="focus card"><h3>Build a baseline</h3><p>Start with a short practice set. Your timing and revision patterns will appear here.</p>' +
      btn("Create a set", "practice") +
      "</div>"
    );
  const gaps = sub
    .map((s, i) => {
      let vs = rows.map((r) => (100 * r.subjects[i]) / (r.maximum / 3)),
        now = mean(vs.slice(-3)),
        target = vs.toSorted((a, b) => a - b)[Math.floor(vs.length * 0.75)];
      return { s, now, target, gap: Math.max(0, target - now) };
    })
    .sort((a, b) => b.gap - a.gap);
  const f = gaps[0],
    gain = Math.round((f.gap * rows.at(-1).maximum) / 300);
  return `<div class="focus card"><div class="eyebrow">${icon("target")} REVISION FOCUS</div><h2>${f.s}</h2><strong>+${gain} <small>mark${gain === 1 ? "" : "s"} of headroom</small></strong><p>Your last ${Math.min(rows.length, 3)} average is ${round(f.now)}%. Reaching your own upper quartile of ${round(f.target)}% would close this gap on a ${rows.at(-1).maximum}-mark paper.</p>${btn("Build a focused set " + icon("arrow-right", 16), "focus:" + f.s)}</div>`;
}
function papers(limit = 99) {
  return (
    '<div class="pair">' +
    modes
      .map(
        (
          e,
          i,
        ) => `<section class="card papers"><div class="row"><h3><span class="tile ${i ? "mint" : ""}">${icon(i ? "orbit" : "graduation-cap", 21)}</span> JEE ${e}</h3><small>${home.papers.filter((p) => p.exam === e).length} papers</small></div>
 ${home.papers
   .filter((p) => p.exam === e)
   .slice(0, limit)
   .map((p) => {
     const h = home.history[p.id],
       a = home.attempts.find((a) => a.paper === p.id && a.mode === "Full");
     return `<div class="paper"><div><b>${p.name}</b><small>${date(p.date, true)} · ${p.count} Q</small></div>
 <div>${a?.finish ? a.score + "/" + a.maximum : h ? h.score + "/" + h.maximum : "—"}<small>${a?.finish ? "Latest" : h ? "Original" : "No score"}</small></div>
 ${limit > 3 ? `<select aria-label="Status for ${p.name} ${e}" data-status="${p.id}">${opts(["To do", "In progress", "Done"], home.prefs.status[p.id])}</select>` : ""}
 ${btn(a && !a.finish ? "Resume" : a ? "Retake" : "Start", "paper:" + p.id, "light")}${a?.finish ? btn(icon("chart-column") + '<span class="sr">Report</span>', "open:" + a.id, "bare") : ""}</div>`;
   })
   .join("")}</section>`,
      )
      .join("") +
    "</div>"
  );
}
function coachCard(advice, action) {
  const trends = action === "historyAI";
  const title = trends ? "JEE " + exam + " analysis" : "Practice coach";
  const start = trends ? "Analyze my history" : "Ask Gemini";
  const intro = trends
    ? "See which subjects explain your score changes and what to test next."
    : "Look for patterns in marks, skips, time spent and answer changes.";
  let body = `<p>${intro}</p>`;
  if (typeof advice === "string" && advice) {
    body = `<div class="aiText">${esc(advice)}</div><small>Refresh to get an analysis with supporting figures.</small>`;
  } else if (advice?.findings?.length) {
    body = `<h2>${esc(advice.headline)}</h2>
      <div class="coachFindings">${advice.findings
        .map(
          (f) => `
        <div>
          <strong>${esc(f.label)}</strong>
          <div class="coachData">${esc(f.detail)}</div>
          <p>${esc(f.interpretation)}</p>
          ${!trends && Number.isInteger(f.question) ? btn("Review Q" + f.question, "detail:" + (f.question - 1), "bare accent", "arrow-up-right") : ""}
        </div>`,
        )
        .join("")}</div>
      <div class="coachNext">
        <div><h4>${icon("target", 16)} Try next</h4><p>${esc(advice.experiment)}</p></div>
        <div><h4>${icon("activity", 16)} How to tell if it helped</h4><p>${esc(advice.measure)}</p></div>
      </div>`;
  }
  return `<section class="card coachCard">
    <div class="row"><h3><span class="geminiStar">✦</span>${title}</h3>
    ${btn(advice ? "Refresh analysis" : start, action, "light", advice ? "refresh-ccw" : "sparkles")}</div>
    ${body}</section>`;
}
function trainingPlan() {
  const learner = home.profile[exam].subjects;
  if (!learner.Physics.model.n) return "";
  const signals = sub.map((subject, i) => {
    const x = learner[subject],
      m = x.model;
    const gap = Math.max(0, (x.upper_quartile_pct ?? m.baseline) - m.baseline);
    const weight = 10 + gap + (1 - x.strength) * 25 + m.variability * 0.3;
    return { subject, i, x, m, gap, weight };
  });
  const total = sum(signals, (x) => x.weight);
  let left = 90;
  for (let [i, x] of signals.entries()) {
    x.minutes = i === 2 ? left : Math.round((90 * x.weight) / total);
    left -= x.minutes;
  }
  const weakest = signals.toSorted((a, b) => a.x.strength - b.x.strength)[0];
  const volatile = signals.toSorted(
    (a, b) => b.m.variability - a.m.variability,
  )[0];
  return `<section class="card"><h3>${icon("sparkles")} Your next 90 minutes</h3>
 <p>Start with ${weakest.subject}. ${volatile.subject} varies most across full papers (standard deviation ${volatile.m.variability} percentage points). Do two short rounds and compare accuracy before increasing speed.</p>
 ${rowsTable(
   [
     "Drill",
     "Fitted baseline",
     "Score variability",
     "Training error",
     "Missed / partial",
     "Practice",
   ],
   signals
     .toSorted((a, b) => b.weight - a.weight)
     .map(({ subject, m, x, minutes }) => [
       subject,
       m.baseline + "%",
       m.variability + " pp",
       m.training_error == null ? "—" : m.training_error + " pp",
       (x.practice.wrong || 0) + (x.practice.partial || 0),
       btn(minutes + " min →", "drill:" + subject + ":" + minutes, "light"),
     ]),
 )}
 <details><summary>How Lakshya learns from your performance</summary><p>The local model fits a baseline to ${learner.Physics.model.n} full JEE ${exam} results. It compares four ways of weighting recent papers, using only earlier scores to estimate each later one. Training error is the average absolute difference in percentage points on those comparisons. These small samples describe practice history and cannot predict an exam rank.</p><p>New full papers update the baselines. Saved responses adjust practice difficulty. Time allocation considers your performance relative to your own stronger papers, score variability and practice results. No data leaves Lakshya unless you approve an AI request.</p></details></section>`;
}
function contextCard(hist) {
  if (hist.length < 2) return "";
  const peak = hist.toSorted((a, b) => b.percentile - a.percentile)[0];
  const percent = hist.toSorted(
    (a, b) => b.score / b.maximum - a.score / a.maximum,
  )[0];
  const item = (p) =>
    `<b>${p.name} · ${date(p.date)}</b> — ${p.score}/${p.maximum} (${pct(p.score, p.maximum)}), percentile ${p.percentile}`;
  return `<section class="card"><h3>${icon("trending-up")} Marks and standing</h3><p>Best percentile · ${item(peak)}</p><p>Best percentage · ${item(percent)}</p><p>${peak.id !== percent.id ? "Your strongest relative result came on a different paper from your highest percentage. Compare the conditions and question mix before judging your progress." : "Your highest percentage and strongest relative result came on the same paper."} The comparison group can change across tests.</p></section>`;
}
let rankMode = "personal";
function rankPlot(rows, series, names) {
  const peak = Math.max(2, ...series.flat().filter(Number.isFinite));
  const x = (i) => 42 + (i * 598) / Math.max(1, rows.length - 1);
  const y = (v) => 23 + ((v - 1) * 149) / (peak - 1);
  const grid = [
    ...new Set([
      1,
      ...[0.25, 0.5, 0.75, 1].map((p) => Math.round((peak - 1) * p) + 1),
    ]),
  ];
  return (
    `<svg class="chart" viewBox="0 0 680 213" role="img" aria-label="${names.join(", ")} ranks. First place at the top">
 ${grid.map((n) => `<path stroke="#e0e6ee" stroke-dasharray="4 4" d="M40 ${y(n)}H659"/><text x="29" y="${y(n) + 4}" text-anchor="end">${n}</text>`).join("")}
 ${series
   .map((vs, k) =>
     vs
       .map((n, i) =>
         n == null
           ? ""
           : `<g>
 ${vs[i - 1] != null ? `<path stroke="${colors[k]}" d="M${x(i - 1)} ${y(vs[i - 1])}L${x(i)} ${y(n)}" stroke-width="2.5"/>` : ""}
 <circle cx="${x(i)}" cy="${y(n)}" r="4.3" stroke-width="2.4" fill="white" stroke="${colors[k]}"/>
 ${names.length === 1 ? `<text text-anchor="middle" x="${x(i)}" y="${y(n) - 10}">#${n}</text>` : ""}
 <title>${names[k]} · ${date(rows[i].date)} · #${n}</title></g>`,
       )
       .join(""),
   )
   .join("")}
 ${rows.map((r, i) => `<text text-anchor="middle" x="${x(i)}" y="201">${date(r.date)}</text>`).join("")}</svg>` +
    (names.length > 1
      ? names
          .map(
            (s, i) =>
              `<span class="legend" style="--c:${colors[i]}">${s}</span>`,
          )
          .join("")
      : "")
  );
}
function rankPanel(rows) {
  if (!rows.length) return "";
  const ranks = rows.map((r) => home.prefs.ranks?.[r.id] || []);
  const overall = rows.map((r, i) => r.rank ?? ranks[i][0] ?? null);
  const known = overall.filter(Number.isFinite);
  const scores = sub.map((_, k) =>
    rows.map((r, i) =>
      rankMode === "entered"
        ? (ranks[i][k + 1] ?? null)
        : 1 +
          rows.filter(
            (p) => p.subjects[k] * r.maximum > r.subjects[k] * p.maximum,
          ).length,
    ),
  );
  return `<div class="pair rankPair"><section class="card"><div class="row"><h3>Test rank · JEE ${exam}</h3><span class="rankBest">Best #${Math.min(...known)}</span></div>
 <p>${known.length} of ${rows.length} test ranks available. Lower is better.</p>${rankPlot(rows, [overall], ["Test"])}<small>ALLEN test cohort ranks and any entries you add. These are practice results, not national JEE ranks.</small></section>
 <section class="card"><div class="row"><h3>Subject ranks</h3>
 <select id="rankMode" aria-label="Subject rank source">${opts(
   [
     ["personal", "My papers"],
     ["entered", "Entered ranks"],
   ],
   rankMode,
 )}</select></div>
 <p>${rankMode === "personal" ? "Each subject ranked against your own " + rows.length + " papers by percentage." : "Subject ranks you entered for each test."}</p>
 ${scores.flat().some(Number.isFinite) ? rankPlot(rows, scores, sub) : '<p class="empty">The report contains subject marks only. Add ranks from your scorecards to plot them here.</p>'}
 </section></div>
 <details class="card"><summary>Add or inspect scorecard ranks</summary><p>Printed ranks are locked. Leave unknown ranks blank.</p>${rowsTable(
   ["Paper", "Test rank", ...sub, ""],
   rows.map((r, i) => [
     date(r.date),
     overall[i] ?? "—",
     ...sub.map((_, j) => ranks[i][j + 1] ?? "—"),
     btn("Edit", "rank:" + r.id, "light"),
   ]),
 )}</details>`;
}
function rankForm(id) {
  const r = home.history[id];
  const values = home.prefs.ranks?.[id] || [];
  modal(`<form id="rankEntry" data-paper="${id}"><h2>Scorecard ranks</h2>
 <p>JEE ${paper(id).exam} · ${date(paper(id).date, true)}</p>
 ${["Test rank", ...sub].map((s, i) => `<label>${s}<input type="number" min="1" max="10000000" name="r${i}" placeholder="Unknown" ${i === 0 && r.rank ? 'disabled value="' + r.rank + '"' : 'value="' + (values[i] ?? "") + '"'}></label>`).join("")}
 <button class="primary full">Save ranks</button></form>`);
}

function overview(detail = false) {
  const hist = series(),
    local = done()
      .filter((a) => a.exam === exam && a.mode === "Full")
      .reverse()
      .map((a) => ({ ...a, date: a.start }));
  const rows = hist.length ? hist : local,
    last = rows.at(-1),
    best = rows.toSorted(
      (a, b) => b.score / b.maximum - a.score / a.maximum,
    )[0];
  const avg = mean(rows.map((r) => (100 * r.score) / r.maximum)),
    delta =
      rows.length < 2
        ? null
        : round(
            100 *
              (last.score / last.maximum -
                rows.at(-2).score / rows.at(-2).maximum),
          );
  const resume = home.attempts.filter((a) => !a.finish);
  const out =
    title(
      detail ? "Performance lab" : "My dashboard",
      hist.length
        ? "Original test results · " +
            hist.length +
            " papers · " +
            date(rows[0].date) +
            " – " +
            date(last.date, true) +
            (home.hasReport
              ? ' · <a class="accent" href="/api/my-report.pdf" download>Download report card (PDF)</a>'
              : "")
        : "Your full-length practice results",
      switcher(),
    ) +
    (!detail
      ? resume
          .map(
            (a) =>
              `<div class="resume row"><b>${icon("timer")} JEE ${a.exam} · ${attemptName(a)}</b> ${btn("Resume", "open:" + a.id, "primary")}</div>`,
          )
          .join("")
      : "") +
    metrics([
      [
        "target",
        "Latest score",
        last ? last.score + "<em> / " + last.maximum + "</em>" : "—",
        delta == null ? "Full paper" : pm(delta) + " pp since previous test",
      ],
      [
        "activity",
        "Average score",
        rows.length ? round(avg) + "%" : "—",
        "Mean of paper percentages",
      ],
      [
        "trending-up",
        "Personal best",
        best ? best.score + "<em> / " + best.maximum + "</em>" : "—",
        best ? best.name + " · " + date(best.date) : "By percentage",
      ],
      [
        "chart-column",
        last?.percentile ? "Latest percentile" : "Practice attempts",
        last?.percentile ?? done().length,
        last?.rank
          ? "Rank " + last.rank
          : last?.percentile
            ? "Rank unavailable"
            : "Completed in Lakshya",
      ],
    ]) +
    `<div class="mainSplit"><section class="card graph"><div class="row"><h3>${detail ? "Subject trends" : "Score trend"}</h3><small>${detail ? "% of subject maximum" : exam === "Main" ? "Marks / 300" : "% of maximum"}</small></div>${chart(rows.slice(-11), detail)}</section>${focus(rows)}</div>`;
  if (!detail)
    return (
      out +
      `<div class="row section"><h2>Recent papers</h2>${btn("All papers " + icon("arrow-right", 16), "papers", "bare accent")}</div>` +
      papers(3)
    );
  const stats = rows.length
    ? '<div class="triple">' +
      sub
        .map((s, i) => {
          let vals = rows.map((r) => (r.subjects[i] * 300) / r.maximum),
            avg = mean(vals),
            recent = mean(vals.slice(-3)),
            drift = round(recent - mean(vals.slice(0, 3)));
          return `<section class="card"><h3 style="color:${colors[i]}">${icon(sym[i])}${s}</h3><h2>${round(avg)}% <small>average</small></h2><div class="bar"><div style="width:${Math.max(0, avg)}%;background:${colors[i]}"></div></div><p>Best ${round(Math.max(...vals))}% · Last 3 vs first 3 ${pm(drift)} pp</p></section>`;
        })
        .join("") +
      "</div>"
    : "";
  return (
    out +
    (hist.length || done().some((a) => a.exam === exam)
      ? coachCard(home.prefs.advice?.[exam], "historyAI")
      : "") +
    rankPanel(hist) +
    stats +
    trainingPlan() +
    contextCard(hist) +
    (hist.length
      ? `<section class="card"><h3>Original results</h3><p>Subject scores use the maximum in brackets. A dash means no rank was supplied.</p>${rowsTable(
          [
            "Paper",
            "Date",
            "Total",
            "Physics",
            "Chemistry",
            "Maths",
            "Rank",
            "Percentile",
          ],
          hist
            .toReversed()
            .map((p) => [
              p.name,
              date(p.date),
              p.score + "/" + p.maximum,
              ...p.subjects.map((v) => v + " / " + p.maximum / 3),
              p.rank ?? "—",
              p.percentile,
            ]),
        )}</section>`
      : "") +
    `<section class="card"><h3>Full-length retakes</h3>${
      local.length
        ? chart(local.slice(-11), true) +
          rowsTable(
            [
              "Paper",
              "Taken",
              "Total",
              "Physics",
              "Chemistry",
              "Maths",
              "vs original",
            ],
            local
              .toReversed()
              .map((a) => [
                a.name,
                date(a.start),
                a.score + "/" + a.maximum,
                ...a.subjects,
                home.history[a.paper]
                  ? pm(a.score - home.history[a.paper].score)
                  : "—",
              ]),
          )
        : "<p>Submit a full paper to compare with your original. Subject drills are kept separate.</p>"
    }</section>`
  );
}
function history() {
  return (
    title("Attempts", "Full papers, subject practice and custom sets.") +
    `<section class="card">${
      home.attempts.length
        ? rowsTable(
            [
              "Test",
              "Started",
              "Mode",
              "Marks",
              "Active time",
              "Revisit gain",
              "",
            ],
            home.attempts.map((a) => [
              "JEE " + a.exam + " · " + attemptName(a),
              date(a.start, true),
              a.mode,
              a.finish ? a.score + "/" + a.maximum : "In progress",
              a.finish ? fmt(a.active) : "—",
              a.finish ? pm(a.changes) : "—",
              btn(a.finish ? "View report" : "Resume", "open:" + a.id, "light"),
            ]),
          )
        : "<p>Submit your first paper to unlock a detailed review.</p>" +
          btn("Choose a paper", "papers", "primary")
    }</section>`
  );
}
function practice() {
  let d = customDefaults;
  customDefaults = {};
  return (
    title(
      "Custom practice",
      "Build a timed set from your papers. Each question keeps its original response format.",
    ) +
    `
 <div class="mainSplit"><form id="custom" class="card stack"><h3>${icon("settings-2")} Configure test</h3>
 <div class="pair"><label>Exam<select name="exam">${opts(modes, exam)}</select></label><label>Subject<select name="subject">${opts(["All", ...sub], d.subject)}</select></label></div>
 <label>Question mix<select name="pattern">${patterns(exam)}</select></label>
 <label>Question pool<select name="pool">${opts(
   [
     ["all", "All questions"],
     ["unattempted", "Unattempted · unseen or skipped"],
     ["mistakes", "Mistakes · incorrect or partial"],
     ["skipped", "Previously skipped only"],
     ["due", "Due for spaced review"],
     ["saved", "Bookmarked"],
   ],
   d.pool,
 )}</select></label>
 <div class="pair"><label>Questions<input type="number" name="count" min="1" max="225" value="${d.count || 15}" required></label><label>Duration (minutes)<input type="number" name="minutes" min="1" max="540" value="30" required></label></div>
 <label class="inline">${icon("sparkles")} Use Gemini to balance difficulty<input type="checkbox" name="ai"></label><small>Review the data before sending. Without Gemini, sampling is randomized across estimated difficulty bands.</small>
 <button class="primary">Prepare practice ${icon("arrow-right")}</button></form>
 <div><section class="card"><h3>${icon("info")} How selection works</h3><p>Question types follow the selected pattern in proportion to the available pool. Sets draw from multiple papers.</p><p>Difficulty estimates use question length, visual space, passages and format. They are not official ratings.</p><p>Only responses submitted here count for mistakes and skips. Historical reports contain subject totals only.</p></section></div></div>`
  );
}
function patterns(e) {
  return opts([
    ["all", "All " + e + " patterns"],
    ...home.papers
      .filter((p) => p.exam === e)
      .map((p) => [p.id, p.name + " · " + p.count + " questions"]),
  ]);
}
function render() {
  let markup = {
    overview,
    analytics: () => overview(true),
    history,
    practice,
    papers: () =>
      title(
        "Test papers",
        "Choose a paper or a single subject. Status labels are yours to set.",
      ) + papers(),
    saved: mistakes,
    settings,
  }[view]();
  frame(markup);
}
function mistakes() {
  let saved = home.prefs.saved,
    rows = home.mistakes || [];
  return (
    title(
      "Mistake book",
      "Come back after 1, 3, 7 and 14 days. A correct answer on or after the due date advances a card. A miss restarts it.",
    ) +
    `<div class="row section">${switcher()}<div class="actions">${btn("Retry mistakes", "retry", "light", "refresh-ccw")}${rows.some((r) => r.exam === exam && r.ready) ? btn("Practice due now", "due", "primary", "timer") : ""}</div></div>
 <div class="card">${
   rows.some((r) => r.exam === exam)
     ? rowsTable(
         [
           "Paper",
           "Subject",
           "Question",
           "Latest",
           "Misses",
           "Next review",
           "Note",
           "",
         ],
         rows
           .filter((r) => r.exam === exam)
           .map((r) => [
             paper(r.paper).name,
             r.subject,
             r.n,
             (saved.includes(r.id) ? "★ " : "") + r.status,
             r.loss ?? "—",
             r.ready ? "Due now" : r.due ? date(r.due, true) : "—",
             esc((home.prefs.notes[r.id] || "").slice(0, 50)),
             btn("Review", "review:" + r.attempt + ":" + r.idx, "light"),
           ]),
       )
     : "<p>Saved and missed questions will appear after you review an attempt.</p>"
 }</div>`
  );
}
function choosePaper(id) {
  const p = paper(id),
    h = home.history[id],
    past = home.attempts.filter((a) => a.paper === id);
  modal(`<div class="eyebrow">JEE ${p.exam} · ${date(p.date, true)}</div><h2>${p.name}</h2><p>${p.count} questions · ${p.maximum} marks ${h ? "· Original score " + h.score + "/" + p.maximum : ""}</p>
 ${["All", ...sub]
   .map((s, i) => {
     let a = past.find((a) => a.subject === s);
     return `<div class="choice"><div><b>${i ? s + " practice" : "Full paper"}</b><small>${i ? 60 : 180} min · ${p.count / (i ? 3 : 1)} questions ${a?.finish ? "· Last " + a.score + "/" + a.maximum : ""}</small></div>
 ${a?.finish ? btn("Report", "open:" + a.id, "bare") : ""}${btn(a && !a.finish ? "Resume" : a ? "Retake" : "Start", a && !a.finish ? "open:" + a.id : "prepare:" + id + ":" + s, "light")}</div>`;
   })
   .join("")}`);
}
const typeLabel = {
  multiple: "One or more correct",
  single: "Single correct",
  integer: "Integer",
  numeric: "Numerical",
};
function candidate(p) {
  prepared = p;
  const d = p.details;
  modal(
    `<div class="sim ${d.exam}">JEE ${d.exam} · Unofficial simulator</div><h2>Candidate login</h2><p>${d.name} · ${d.subject === "All" ? d.mode : d.subject} · ${d.minutes} minutes</p><label>Candidate ID<input disabled value="${esc(home.prefs.name || "Practice candidate")}"></label><label>Simulation PIN<input disabled value="••••••"></label><small>This practice login is simulated. No credentials needed.</small>${btn("Sign In", "instructions", "primary full")}</div>`,
  );
}
const legends = [
  "Not visited",
  "Not answered",
  "Answered",
  "Marked for review",
  "Answered & marked for review",
];
function instructions() {
  const d = prepared.details;
  modal(
    `<div class="sim ${d.exam}">JEE ${d.exam} · ${d.name}</div>
 <h2>General instructions</h2><b>${d.minutes} minutes · ${sum(prepared.rules, (r) => r[5])} questions · ${sum(prepared.rules, (r) => r[3] * r[5])} marks</b>
 <ol><li>The server clock continues through refresh, exit or connection loss. At zero, the last synced responses are submitted.</li><li>Choose an answer, then Save & Next or Mark for Review & Next to record it. Navigation alone keeps an unscored draft. Clear Response removes the saved answer.</li><li>Answered and marked questions count. For multi-select, exact sets earn full marks. A strict nonempty subset earns +1 per correct option. Any wrong choice incurs the section penalty.</li><li>Use the virtual keypad for numeric responses. Original question numbers restart within sections. Use the palette to navigate.</li></ol>
 <p>Practice timing and marking assumptions match the reported maximums for full papers. The PDFs omit time and penalty instructions. This is an unofficial simulation.</p>
 ${rowsTable(
   ["Subject", "Section", "Type", "Correct", "Wrong", "Count"],
   prepared.rules.map(([s, c, k, v, n, l]) => [
     s,
     c,
     typeLabel[k],
     pm(v),
     n,
     l,
   ]),
 )}
 <label class="inline"><input id="ack" type="checkbox">I have read the instructions and agree to start.</label>${btn("I am ready to begin", "start", "primary full")}`,
    "wide",
  );
}
const status = (s, id) =>
  s.review.includes(id)
    ? s.answers[id]
      ? 4
      : 3
    : s.answers[id]
      ? 2
      : s.visits.some((v) => v.id === id)
        ? 1
        : 0;
let a,
  s,
  visit,
  tick,
  lastTick,
  baseline,
  zoom = 1,
  sending,
  queued,
  conflict,
  offset,
  media = {},
  timer,
  filter = "all",
  subjectFilter = "All",
  report;
const elapsed = () =>
  Math.max(
    0,
    Math.min(a.deadline - a.start, (Date.now() + offset) / 1000 - a.start),
  );
const remaining = () =>
  Math.max(0, Math.ceil(a.deadline - a.start - elapsed()));
const storage = () => "orbit:" + home.email + ":" + a.id;
const img = (id, kind = "q", attempt = a) =>
  "/api/media/" + attempt.id + "/" + id + "/" + kind;
function accountTime() {
  const t = performance.now();
  if (active && visit && baseline)
    visit.time += Math.max(0, Math.min((t - lastTick) / 1000, 3));
  lastTick = t;
  baseline = !document.hidden && document.hasFocus();
}
function persist() {
  if (!active || conflict) return;
  try {
    localStorage.setItem(
      storage(),
      JSON.stringify({ rev: a.revision, state: s }),
    );
  } catch {
    toast("Browser storage unavailable. Stay connected.");
  }
}
function stop() {
  active = null;
  clearInterval(tick);
  visit = null;
  queued = false;
  baseline = false;
  conflict = false;
  observer?.disconnect();
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  media = {};
}
function updateClock() {
  if (!active) return;
  accountTime();
  const r = remaining();
  $("#clock").textContent =
    String(Math.floor(r / 3600)).padStart(2, "0") + ":" + fmt(r % 3600);
  $("#clock").classList.toggle("red", r < 300);
  if (r === 0) {
    $(".exam").inert = true;
    if (!box.open || !box.querySelector(".timesup"))
      modal(
        '<h2 class="timesup">Time is up</h2><p>Finalizing saved answers. Reconnect if offline.</p>',
      );
    if (!sending) sync(true);
  }
}
async function sync(submit = false) {
  if (!active || conflict) return;
  accountTime();
  persist();
  if (sending) {
    queued = true;
    if (submit) {
      await sending;
      if (active) return sync(true);
    }
    return;
  }
  const attempt = a,
    snap = JSON.stringify(s);
  $("#sync").textContent = "Saving…";
  sending = (async () => {
    try {
      const result = await api("attempt/" + attempt.id, {
        revision: attempt.revision,
        state: JSON.parse(snap),
        submit,
      });
      if (active !== attempt.id) return;
      if (result.finish) {
        try {
          localStorage.removeItem(storage());
        } catch {}
        stop();
        box.close();
        await navigate("open/" + result.id, true);
        return;
      }
      a.revision = result.revision;
      persist();
      $("#sync").textContent = "Saved";
    } catch (e) {
      if (!active || attempt.id !== active) return;
      $("#sync").textContent = "Not synced";
      if (e.status === 401) {
        stop();
        login();
        toast("Sign in to resume your test.");
        return;
      }
      if (e.status === 409) {
        const fresh = await api("attempt/" + a.id).catch(() => null);
        if (!fresh) return;
        if (fresh.finish) {
          location.reload();
          return;
        }
        if (
          fresh.revision === a.revision + 1 &&
          JSON.stringify(fresh.state?.answers) === JSON.stringify(s.answers) &&
          fresh.state?.current === s.current
        ) {
          a.revision = fresh.revision;
          queued = true;
        } else {
          conflict = true;
          $(".exam").inert = true;
          modal(
            "<h2>Test open elsewhere</h2><p>Reload this page to use the latest saved responses.</p>" +
              btn("Reload", "reload", "primary"),
          );
        }
      } else if (submit || e.status) toast(e.message || "Reconnect to submit");
    }
  })();
  await sending;
  sending = null;
  if (queued && active) {
    queued = false;
    sync();
  }
}
function go(id, refresh = false) {
  accountTime();
  if (s.current !== id) zoom = 1;
  s.current = id;
  if (!refresh || !s.visits.length) {
    visit = {
      id,
      at: elapsed(),
      time: 0,
      answer: s.answers[id] || "",
      changes: 0,
    };
    s.visits.push(visit);
  } else visit = s.visits.at(-1);
  lastTick = performance.now();
  baseline = !document.hidden && document.hasFocus();
  drawExam();
  persist();
  sync();
}
function move(mark) {
  const id = s.current;
  if (id in s.pending) {
    if (s.pending[id]) s.answers[id] = s.pending[id];
    else delete s.answers[id];
    delete s.pending[id];
  }
  visit.answer = s.answers[id] || "";
  s.review = s.review.filter((x) => x !== id);
  if (mark) s.review.push(id);
  const i = a.ids.indexOf(id);
  if (i + 1 < a.ids.length) go(a.ids[i + 1]);
  else {
    drawExam();
    sync();
    confirmSubmit();
  }
}
let observer;
const imageLoads = new Map();
async function fetchViews(test, id) {
  if (media[id]) return media[id];
  const key = test.id + "/" + id;
  if (!imageLoads.has(key)) {
    const loading = fetch(img(id, "views", test))
      .then(async (response) => {
        if (!response.ok) throw Error("Unable to load this question.");
        const images = await response.json();
        if (active === test.id) media[id] = images;
        return images;
      })
      .finally(() => imageLoads.delete(key));
    imageLoads.set(key, loading);
  }
  return imageLoads.get(key);
}
function fitQuestion() {
  const pane = $(".qscroll"),
    stage = $(".sheet");
  if (!pane || !stage) return;
  const padding = getComputedStyle(pane);
  const w =
      pane.clientWidth -
      parseFloat(padding.paddingLeft) -
      parseFloat(padding.paddingRight) -
      3,
    h =
      pane.clientHeight -
      parseFloat(padding.paddingTop) -
      parseFloat(padding.paddingBottom) -
      3;
  if (w <= 0 || h <= 0) return;
  // Source scans are 216 dpi. Keep normal type close to 16 CSS pixels on
  // laptops, leaving room for the palette and the complete answer area.
  const ceiling = Math.min(0.49, Math.max(0.425, w / 2150));
  const numeric = !!$("#num");
  // Compare stacked, two-column and split layouts at the same source scale.
  // Each image keeps its original aspect ratio, including shared passages.
  const layouts = numeric
    ? ["stacked", "split"]
    : ["stacked", "matrix", "split"];
  const images = [...stage.querySelectorAll("img")];
  const setSize = (scale) =>
    images.forEach(
      (im) =>
        (im.style.width =
          Math.max(1, Math.floor(+im.getAttribute("width") * scale)) + "px"),
    );
  let best = 0,
    layout = "stacked";
  for (const mode of layouts) {
    stage.className = "sheet " + mode;
    let lo = 0,
      hi = ceiling;
    for (let n = 0; n < 8; n++) {
      const mid = (lo + hi) / 2;
      setSize(mid);
      if (stage.offsetWidth <= w && stage.offsetHeight <= h) lo = mid;
      else hi = mid;
    }
    if (lo > best + 0.012 || !best) {
      layout = mode;
      best = lo;
    }
    if (best > ceiling - 0.01) break;
  }
  stage.className = "sheet " + layout;
  setSize(best);
  if (best < ceiling - 0.01) {
    // Fit the choices separately. A full-width stem on a phone shouldn't
    // shrink short mathematical expressions in the remaining vertical space.
    for (const group of [images.slice(1), images.slice(0, 1)]) {
      if (!group.length) continue;
      let lo = best,
        hi = ceiling;
      const scale = (v) =>
        group.forEach(
          (im) =>
            (im.style.width =
              Math.max(1, Math.floor(+im.getAttribute("width") * v)) + "px"),
        );
      for (let n = 0; n < 7; n++) {
        const mid = (lo + hi) / 2;
        scale(mid);
        if (stage.offsetWidth <= w && stage.offsetHeight <= h) lo = mid;
        else hi = mid;
      }
      scale(lo);
    }
  }
  for (const im of images)
    im.style.width =
      Math.max(1, Math.floor(parseFloat(im.style.width) * zoom)) + "px";
  const fit = $('[data-do="fit"]');
  if (fit)
    fit.textContent = zoom === 1 ? "Fit" : Math.round(zoom * 100) + "% · Fit";
  if (zoom === 1) pane.scrollTo(0, 0);
}
async function renderQuestion(test, q, i) {
  observer?.disconnect();
  const pane = $(".qscroll");
  let images;
  try {
    images = media[q.id] || (await fetchViews(test, q.id));
  } catch {
    if (pane.isConnected)
      pane.innerHTML = `<p>Question unavailable. Reconnect to load the source.</p>${btn("Retry", "retryView")}`;
    return;
  }
  if (!pane.isConnected) return;
  const picture = (n, label) =>
    `<img class="${n ? "choiceImg" : "stem"}" width="${images[n][0]}" height="${images[n][1]}" alt="${label}" src="data:image/png;base64,${images[n][2]}">`;
  const val = s.pending[q.id] ?? s.answers[q.id] ?? "";
  const keypad = `<div class="keypad"><input id="num" readonly aria-label="Numeric response" value="${esc(val)}">${["7", "8", "9", "4", "5", "6", "1", "2", "3", "0", "-", ".", "⌫", "Clear"].map((k) => btn(k, "key:" + k, k === "." && q.kind === "integer" ? "invisible" : "")).join("")}</div>`;
  pane.innerHTML = `<div class="sheet">${picture(0, "Question " + (i + 1) + " · printed number " + q.local)}
 <div class="controls">${images.length === 1 ? keypad : [..."ABCD"].map((letter, n) => `<label class="option"><input type="${q.kind === "multiple" ? "checkbox" : "radio"}" name="answer" value="${letter}" ${val.includes(letter) ? "checked" : ""}>${picture(n + 1, "Option " + letter)}</label>`).join("")}</div></div>`;
  fitQuestion();
  observer = new ResizeObserver(fitQuestion);
  observer.observe(pane);
  const sheet = pane.querySelector(".sheet");
  await Promise.allSettled(
    [...sheet.querySelectorAll("img")].map((im) => im.decode()),
  );
  if (sheet.isConnected) fitQuestion();
}

function drawExam() {
  let i = a.ids.indexOf(s.current),
    q = a.questions[i],
    main = a.exam === "Main";
  const subs = [...new Set(a.questions.map((q) => q.subject))];
  const group = (x) => (a.mode === "Custom" ? typeLabel[x.kind] : x.section);
  const pool = a.questions.filter((x) => x.subject === q.subject),
    tabs = [...new Set(pool.map(group))];
  const idx = (x) => a.ids.indexOf(x.id);
  const palette = main ? a.questions : pool;
  root.innerHTML = `<div class="exam ${a.exam}">
 <header><div class="examBrand"><img class="examLogo" src="/exam-logo/${main ? "nta" : "iitd"}" alt="${main ? "NTA" : "IIT Delhi"}"><b>${main ? "JEE (Main)" : "JEE (Advanced)"} <span> · ${a.name}</span></b><small>Unofficial practice</small></div>
 <div>${document.fullscreenEnabled ? btn("Full screen", "fullscreen", "bare wideControl") : ""}${btn("Instructions", "help", "bare", "info")}${btn("Exit", "exit", "bare")}</div></header>
 <div class="examTop"><b>${a.mode === "Full" ? "Full test" : a.mode + " practice"} · English</b><small id="pending">${q.id in s.pending ? "Draft · save to count" : ""}</small><span id="sync">Saving…</span><strong>Time Left <span id="clock"></span></strong></div>
 <div class="examBody${s.hidePalette ? " noPalette" : ""}"><div class="examLeft">
 <div class="tabs">${subs.map((subj) => btn(subj, "go:" + poolFirst((x) => x.subject === subj), q.subject === subj ? "selected" : "")).join("")}</div>
 <div class="tabs sections">${tabs.map((t) => btn((a.mode === "Custom" ? "" : "Section ") + t, "go:" + poolFirst((x) => x.subject === q.subject && group(x) === t), group(q) === t ? "selected" : "")).join("")}</div>
 <div class="questionInfo"><b>Question No. ${i + 1}</b><span class="format">${typeLabel[q.kind]}</span><span class="green">+${q.points}</span><span class="red">${q.penalty}</span>
 <span class="push"><button type="button" data-do="minus" aria-label="Zoom out" class="bare">${icon("zoom-out")}</button>${btn("Fit", "fit", "bare")}<button type="button" data-do="plus" aria-label="Zoom in" class="bare">${icon("zoom-in")}</button></span></div>
 <div class="questionPane"><div class="qscroll"><p>Loading question…</p></div>
 <button type="button" class="paletteToggle" data-do="palette" aria-expanded="${!s.hidePalette}" aria-label="Toggle question palette">${s.hidePalette ? "‹" : "›"}</button></div>
 <div class="examActions">${main ? btn("Save & Next", "save", "save") + btn("Save & Mark for Review", "mark", "mark") : ""}${btn("Clear Response", "clear")}${btn("Mark for Review & Next", "mark", "review")}${main ? "" : btn("Save & Next", "save", "save")}</div>
 ${main ? `<div class="examBottom">${btn("« Back", "backq")}${btn("Next »", "nextq")}</div>` : ""}</div>
 <div class="examRight"><div class="candidate">${avatar()}<div><small>Candidate</small><b>${esc(home.prefs.name || "Practice candidate")}</b></div></div><div class="legendGrid">${legends.map((l, t) => `<span><i class="pnum st${t}">${palette.filter((x) => status(s, x.id) === t).length}</i>${l}</span>`).join("")}</div>
 <h4>${main ? "Question Palette" : q.subject + " · Choose a Question"}</h4>
 <div class="palette">${palette.map((x) => btn(idx(x) + 1, "go:" + idx(x), "pnum st" + status(s, x.id) + (q.id === x.id ? " here" : ""))).join("")}</div>
 <div class="submitBar">${btn("Submit", "submit", "submit")}</div></div></div></div>`;
  icons();
  renderQuestion(a, q, i);
  $(".pnum.here")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  updateClock();
  function poolFirst(fn) {
    return a.questions.findIndex(fn);
  }
}
async function warmup(test) {
  const queue = test.ids.filter((id) => !media[id]);
  async function next() {
    while (queue.length && active === test.id) {
      const id = queue.shift();
      try {
        await fetchViews(test, id);
      } catch {
        return;
      }
    }
  }
  await Promise.all([next(), next(), next()]);
}
function startExam(data) {
  zoom = 1;
  a = data;
  active = a.id;
  offset = 1000 * a.now - Date.now();
  let local;
  try {
    local = JSON.parse(localStorage.getItem(storage()));
  } catch {}
  s = local?.rev === a.revision ? local.state : a.state;
  if (!s.current)
    s = { current: a.ids[0], answers: {}, pending: {}, review: [], visits: [] };
  go(s.current, true);
  warmup(a);
  let t = 0;
  tick = setInterval(() => {
    updateClock();
    persist();
    if (++t % 5 === 0 && remaining() > 0) sync();
  }, 1000);
}
function confirmSubmit() {
  let drafts = Object.keys(s.pending).length;
  modal(
    `<h2>Submit test?</h2><p>${Object.keys(s.answers).length} saved responses · ${a.ids.length} questions. Answered review items will be evaluated.</p>${drafts ? '<p class="red">' + drafts + " unsaved draft(s). Return and use Save & Next to count them.</p>" : ""}
 ${rowsTable(
   ["Subject", ...legends],
   sub
     .map((t) => [
       t,
       ...legends.map(
         (_, n) =>
           a.questions.filter((q) => q.subject === t && status(s, q.id) === n)
             .length,
       ),
     ])
     .filter((r) => sum(r.slice(1))),
 )}
 <div class="actions">${btn("Return to test", "close")}${btn("Confirm submission", "confirm", "primary")}</div>`,
    "wide",
  );
}
function reviewPage(data) {
  report = data;
  const { report: r, state: t, questions: qs } = data;
  const rows = r.rows.map((x, i) => ({ ...x, ...qs[i], idx: i })),
    attempted = rows.filter((x) => !["blank", "ungraded"].includes(x.status));
  const fatigue = rows
    .filter((x) => x.marks <= 0)
    .sort((a, b) => b.seconds - a.seconds);
  const lost = -sum(rows, (x) => Math.min(0, x.marks));
  const gain = sum(rows, (x) => x.delta),
    edits = sum(rows, (x) => x.changes);
  const start = data.start,
    visits = t.visits || [],
    span = Math.max(1, r.elapsed >= 7200 ? 3600 : r.elapsed / 3);
  const stat = (rs) => [
    sum(rs, (x) => x.marks) +
      " / " +
      sum(rs, (x) => (x.status === "ungraded" ? 0 : x.points)),
    ...["correct", "partial", "wrong", "blank", "ungraded"].map(
      (s) => rs.filter((x) => x.status === s).length,
    ),
    fmt(sum(rs, (x) => x.seconds)),
    pm(sum(rs, (x) => x.delta)),
  ];
  const subjects = [...new Set(rows.map((x) => x.subject))];
  const table = [
    ...subjects.flatMap((s) => {
      let rs = rows.filter((x) => x.subject === s);
      const name = (q) =>
        data.mode === "Custom" ? typeLabel[q.kind] : "Section " + q.section;
      return [
        ["<b>" + s + "</b>", ...stat(rs)],
        ...[...new Set(rs.map(name))].map((k) => [
          k,
          ...stat(rs.filter((x) => name(x) === k)),
        ]),
      ];
    }),
    ["Total", ...stat(rows)],
  ];
  const bins = Array.from({ length: 12 }, (_, i) => {
    let lo = (i * r.elapsed) / 12,
      hi = ((i + 1) * r.elapsed) / 12;
    return (
      "<div>" +
      sub
        .map(
          (s, k) =>
            '<i title="' +
            s +
            '" style="background:' +
            colors[k] +
            ";height:" +
            (sum(visits, (v) =>
              qs[data.ids.indexOf(v.id)]?.subject === s
                ? Math.max(0, Math.min(hi, v.at + v.time) - Math.max(lo, v.at))
                : 0,
            ) *
              100) /
              Math.max(0.01, hi - lo) +
            '%"></i>',
        )
        .join("") +
      "</div>"
    );
  });
  function pace(lo, hi) {
    let ids = new Set(
      visits.filter((v) => v.at >= lo && v.at < hi).map((v) => v.id),
    );
    const time = sum(visits, (v) =>
      Math.max(0, Math.min(hi, v.at + v.time) - Math.max(lo, v.at)),
    );
    let scored = rows.filter((x) => {
      let v = visits[x.orders.at(-1) - 1];
      return v && v.at >= lo && v.at < hi;
    });
    return [
      ids.size,
      fmt(Math.min(time, hi - lo)),
      sum(scored, (x) => x.marks),
    ];
  }
  const prev = done().find(
    (x) =>
      x.id !== data.id &&
      x.start <= start &&
      x.paper === data.paper &&
      x.subject === data.subject &&
      x.mode === data.mode &&
      x.maximum === r.maximum,
  );
  const h = home.history[data.paper],
    original =
      h &&
      (data.mode === "Full" ? h.score : h.subjects[sub.indexOf(data.subject)]);
  const diff =
    original != null
      ? pm(r.score - original) + " vs original"
      : prev
        ? pm(r.score - prev.score) + " vs prior attempt"
        : "First comparable attempt";
  const losses = subjects
    .map((s) => ({
      name: s,
      value: sum(rows, (x) =>
        x.subject === s && x.status !== "ungraded" ? x.points - x.marks : 0,
      ),
    }))
    .sort((a, b) => b.value - a.value);
  const slow = fatigue[0],
    budget = Math.round((data.minutes * 60) / rows.length);
  const tips = [
    losses[0].value
      ? `<b>${losses[0].name} · ${losses[0].value} marks left</b><p>Start here. Reattempt missed items without the timer, then try a timed set.</p>`
      : "<b>Full marks</b><p>Try a fresh set at the same pace before shortening your time limit.</p>",
    slow?.seconds
      ? `<b>Q${slow.idx + 1} took ${fmt(slow.seconds)}</b><p>No positive marks. Try a first-pass checkpoint at ${fmt(budget)} per question. Flag it and return with time in hand.</p>`
      : `<b>${pct(r.active, r.elapsed)} active time</b><p>Check your pace every ${Math.max(1, Math.round(data.minutes / 3))} minutes.</p>`,
    `<b>Revisits earned ${pm(gain)} marks</b><p>${gain < 0 ? "Before switching an answer, identify a concrete error." : gain > 0 ? "Protect a second pass for solvable questions." : "Review high-confidence items first."} ${lost ? lost + " marks went to penalties." : ""}</p>`,
  ];
  frame(`${btn("All attempts", "history", "bare accent", "arrow-left")}
 ${title(data.name + " · " + data.exam, date(data.start, true) + " · " + data.mode + " · " + data.subject + " · Practice scoring", btn("Retake", "retake", "primary", "refresh-ccw"))}
 ${metrics([
   ["target", "Score", r.score + "<em> / " + r.maximum + "</em>", diff],
   [
     "check-check",
     "Fully correct",
     pct(rows.filter((x) => x.status === "correct").length, attempted.length),
     attempted.length + " attempted · " + lost + " lost to negatives",
   ],
   [
     "timer",
     "Active time",
     fmt(r.active),
     fmt(Math.max(0, r.elapsed - r.active)) +
       " away / inactive · " +
       fmt(r.elapsed) +
       " elapsed",
   ],
   [
     "activity",
     "Revisit gain",
     pm(gain),
     r.switches + " switches · " + edits + " edits",
   ],
 ])}
 <div class="triple">${tips.map((v, i) => `<section class="card"><span class="eyebrow">0${i + 1}</span>${v}</section>`).join("")}</div>
 ${coachCard(data.coach, "coach")}
 <section class="card"><h3>Score breakdown</h3>${rowsTable(["Subject / section", "Marks", "Correct", "Partial", "Wrong", "Blank", "Ungraded", "Active", "Revisit Δ"], table)}</section>
 <div class="pair"><section class="card"><h3>Pacing</h3><div class="pace">${bins.join("")}</div>${sub.map((s, i) => `<span class="legend" style="--c:${colors[i]}">${s}</span>`).join("")}
 ${rowsTable(
   ["Window", "Q visits¹", "Active", "Marks²"],
   [
     ["First " + fmt(span), ...pace(0, span)],
     [
       "Last " + fmt(span),
       ...pace(Math.max(0, r.elapsed - span), r.elapsed + 0.01),
     ],
   ],
 )}
 <small>¹ Unique questions entered. ² Marks assigned to the start of the final visit. Grey indicates inactive time.</small></section>
 <section class="card"><h3>Where time went</h3>${rows
   .toSorted((a, b) => b.seconds - a.seconds)
   .slice(0, 5)
   .map(
     (x) =>
       `<div class="row timeRow">${btn("Q" + (x.idx + 1), "detail:" + x.idx, "bare accent")} ${x.subject}<div class="bar"><div style="width:${(x.seconds * 100) / Math.max(1, ...rows.map((r) => r.seconds))}%"></div></div>${fmt(x.seconds)} <b>${pm(x.marks)}</b></div>`,
   )
   .join("")}
 <details><summary>Visit order · ${visits.length} visits</summary><p>${visits.map((v) => "Q" + (data.ids.indexOf(v.id) + 1)).join(" → ")}</p></details></section></div>
 <section class="card"><div class="row"><h3>Question review</h3><div class="actions"><select id="rf" aria-label="Result">${opts(["all", "correct", "wrong", "partial", "blank", "ungraded", "revisited", "saved"], filter)}</select><select id="sf" aria-label="Subject">${opts(["All", ...sub], subjectFilter)}</select></div></div>
 ${rowsTable(
   [
     "Q",
     "Subject",
     "Yours",
     "Key",
     "Result",
     "Marks",
     "Time",
     "Revisits",
     "Δ",
     "",
   ],
   rows
     .filter(
       (x) =>
         (subjectFilter === "All" || x.subject === subjectFilter) &&
         (filter === "all" ||
           x.status === filter ||
           (filter === "revisited" && x.orders.length > 1) ||
           (filter === "saved" && home.prefs.saved.includes(x.id))),
     )
     .map((x) => [
       x.idx + 1,
       x.subject,
       esc(x.value || "—"),
       x.key,
       `<span class="tag ${x.status}">${x.status}</span>`,
       pm(x.marks),
       fmt(x.seconds),
       Math.max(0, x.orders.length - 1),
       pm(x.delta),
       btn("Review", "detail:" + x.idx, "light"),
     ]),
 )}</section>`);
}
function detail(i) {
  const q = report.questions[i],
    row = report.report.rows[i],
    saved = home.prefs.saved.includes(q.id);
  modal(
    `<div class="eyebrow">${q.subject} · Q${i + 1} · ${pm(row.marks)} marks</div><h2>${paper(q.paper).name} · ${paper(q.paper).exam}</h2>
 <small>Source Q${q.n} · Section ${q.section}, printed ${q.local} · page ${[...new Set(q.pages)].join(", ")}</small>
 <img class="source" src="${img(q.id, "q", report)}">
 <div class="row"><b>Yours · ${esc(row.value || "Blank")}</b><b>Key · ${row.key || "Unavailable"}</b>${btn(saved ? "Unsave" : "Bookmark", "bookmark:" + i, "light", "bookmark")}</div>
 <p>Visits ${row.orders.join(", ") || "—"} · ${fmt(row.seconds)} active · ${row.changes} edits · ${pm(row.delta)} on revisits</p>
 <details><summary>Visit log</summary>${rowsTable(
   ["Visit", "Entered", "Active", "Last saved", "Edits"],
   row.orders.map((o) => {
     const v = report.state.visits[o - 1];
     return [o, fmt(v.at), fmt(v.time), esc(v.answer || "—"), v.changes];
   }),
 )}</details>
 <h3>Provided solution</h3>${row.solved ? `<img class="source" src="${img(q.id, "s", report)}">` : "<p>No worked solution was supplied for this question.</p>"}
 <label>My revision note<textarea id="note" maxlength="1500" placeholder="Which step would you change?">${esc(home.prefs.notes[q.id] || "")}</textarea></label>
 <div class="actions">${btn("Save note", "note:" + i, "primary")}${i ? btn("Previous", "detail:" + (i - 1)) : ""}${i + 1 < report.questions.length ? btn("Next", "detail:" + (i + 1)) : ""}</div>`,
    "wide",
  );
}
function aiForm(data, mode) {
  cache = { data, mode };
  modal(`<h2>${mode === "balance" ? "Gemini question selection" : "Practice coach"}</h2>
 <p>Google Gemini · 3.1 Flash-Lite. Your request includes aggregate scores and ${mode === "balance" ? "candidate indexes with estimated difficulty" : mode === "history" ? "subject trends, percentiles, practice statistics and score comparisons" : "question-level performance metrics"}. The analysis excludes names, question text, submitted answers and answer keys. Provider charges and retention policies may apply.</p>
 <details><summary>Preview full data</summary><pre>${esc(JSON.stringify(data.payload, null, 2))}</pre></details>
 <form id="ai"><div class="keyChoice">${home.hasGeminiKey ? "<p>Using your saved Gemini key.</p>" : geminiField() + '<label class="inline"><input type="checkbox" name="remember" checked> Save this key to my account</label><small>Stored encrypted. Uncheck to use it just once.</small>'}</div><button class="primary">Send to Gemini</button></form>`);
}
box.addEventListener("close", () => {
  if (!box.open) box.querySelector("#ai")?.reset();
});
async function navigate(route, replace = false) {
  if (active && route !== "open/" + active) {
    if (sending) await sending;
    await sync();
    if (sending) await sending;
    if (active && $("#sync")?.textContent !== "Saved") {
      window.history.replaceState(null, "", "#open/" + active);
      toast("Your answers are still on this device. Reconnect before exiting.");
      return;
    }
    stop();
  }
  box.close();
  if (location.hash !== "#" + route)
    window.history[replace ? "replaceState" : "pushState"](
      null,
      "",
      "#" + route,
    );
  const nextHome = await api("home");
  home = nextHome;
  const [where, id] = route.split("/");
  view = where in links ? where : "overview";
  if (where === "open" && id) {
    const data = await api("attempt/" + id);
    if (data.finish) {
      try {
        localStorage.removeItem("orbit:" + home.email + ":" + data.id);
      } catch {}
      view = "report";
      filter = "all";
      subjectFilter = "All";
      reviewPage(data);
    } else startExam(data);
  } else render();
  scrollTo(0, 0);
}
function edit(value) {
  if (!active) return;
  const id = s.current;
  if (value !== (s.pending[id] ?? s.answers[id] ?? "")) visit.changes++;
  if (value === (s.answers[id] || "")) delete s.pending[id];
  else s.pending[id] = value;
  $("#pending").textContent = id in s.pending ? "Draft · save to count" : "";
  persist();
}
function keypad(k) {
  const input = $("#num");
  if (!input) return;
  let v = input.value;
  let x =
    k === "Clear"
      ? ""
      : k === "⌫"
        ? v.slice(0, -1)
        : k === "-"
          ? v.startsWith("-")
            ? v.slice(1)
            : "-" + v
          : v + k;
  if (
    x.length > 18 ||
    !/^-?\d*\.?\d*$/.test(x) ||
    (x.includes(".") &&
      a.questions[a.ids.indexOf(s.current)].kind === "integer")
  )
    return;
  input.value = x;
  edit(["-", ".", "-."].includes(x) ? "" : x);
}
async function action(act) {
  const [key, x, y] = act.split(":");
  if (key in links) return navigate(key);
  if (key === "signin" || key === "register") return login(key === "register");
  if (key === "generateCode" || key === "showCode") {
    const input = $("#login [name=password]");
    if (key === "generateCode") {
      const bytes = crypto.getRandomValues(new Uint8Array(18));
      input.value = btoa(String.fromCharCode(...bytes))
        .replaceAll("+", "-")
        .replaceAll("/", "_");
    }
    input.type =
      key === "generateCode" || input.type === "password" ? "text" : "password";
    $('[data-do="showCode"]').textContent =
      input.type === "text" ? "Hide code" : "Show code";
    if (key === "generateCode") {
      input.focus();
      input.select();
    }
    return;
  }
  if (key === "copyInvite") {
    const field = $("#inviteLink");
    field.select();
    try {
      await navigator.clipboard.writeText(field.value);
      $("[data-do=copyInvite]").textContent = "Copied";
    } catch {
      toast("Link selected. Copy it manually.");
    }
    return;
  }
  if (key === "manage") {
    const person = home.members[+y];
    const label = {
      pause: "Pause access",
      resume: "Restore access",
      cancel: "Cancel invitation",
    }[x];
    return modal(
      `<h2>${label}?</h2><p>${esc(person.email)}</p><div class="actions">${btn("Go back", "close")}${btn(label, "applyAccess:" + x + ":" + y, "primary")}</div>`,
    );
  }
  if (key === "applyAccess") {
    const result = await api("access", {
      email: home.members[+y].email,
      operation: x,
    });
    home.members = result.members;
    box.close();
    render();
    return toast("Access updated");
  }
  if (key === "rank") return rankForm(x);
  if (key === "revealKey") {
    const field = $("#geminiKey"),
      button = $('[data-do="revealKey"]');
    const hidden = field.type === "password";
    field.type = hidden ? "text" : "password";
    button.setAttribute("aria-label", hidden ? "Hide API key" : "Show API key");
    button.innerHTML = icon(hidden ? "eye-off" : "eye");
    icons();
    return;
  }
  if (key === "clearKey") {
    await updateGeminiKey({ remove: true });
    render();
    return toast("Gemini key removed from your account");
  }
  if (key === "removePic") {
    pendingPicture = "";
    $("#avatarFile").value = "";
    $("#pic").innerHTML = `<span class="avatar">${initials()}</span>`;
    return;
  }
  if (key === "close") return box.close();
  if (key === "reload") return location.reload();
  if (key === "menu") return $("aside").classList.toggle("show");
  if (key === "logout") {
    await api("logout", {});
    for (const k of Object.keys(localStorage))
      if (k.startsWith("orbit:" + home.email + ":")) localStorage.removeItem(k);
    window.history.replaceState(null, "", "/");
    return location.reload();
  }
  if (key === "google") {
    location.assign((await api("google", {})).url);
    return;
  }
  if (key === "exam") {
    exam = x;
    return render();
  }
  if (key === "paper") return choosePaper(x);
  if (key === "focus" || key === "retry" || key === "due") {
    customDefaults =
      key === "focus"
        ? { subject: x, count: 10 }
        : {
            pool: key === "due" ? "due" : "mistakes",
            count: Math.max(
              1,
              Math.min(
                15,
                home.mistakes.filter(
                  (r) =>
                    r.exam === exam &&
                    (key === "due"
                      ? r.ready
                      : ["wrong", "partial"].includes(r.status)),
                ).length,
              ),
            ),
          };
    return navigate("practice");
  }
  if (key === "drill")
    return candidate(
      await api("prepare", {
        exam,
        subject: x,
        minutes: +y,
        count: Math.max(1, Math.round(+y / (exam === "Main" ? 2.4 : 3.33))),
        pool: "all",
      }),
    );
  if (key === "prepare")
    return candidate(await api("prepare", { paper: x, subject: y }));
  if (key === "instructions") return instructions();
  if (key === "start") {
    if (!$("#ack").checked)
      return toast("Please acknowledge the instructions first.");
    let data = await api("start", { draft: prepared.draft, ack: true });
    return navigate("open/" + data.id);
  }
  if (key === "open" || key === "review") {
    await navigate("open/" + x);
    if (y !== undefined) detail(+y);
    return;
  }
  if (key === "retake") {
    exam = report.exam;
    if (report.paper)
      return candidate(
        await api("prepare", { paper: report.paper, subject: report.subject }),
      );
    return candidate(await api("repeat/" + report.id, {}));
  }
  if (key === "detail") return detail(+x);
  if (key === "bookmark" || key === "note") {
    let id = report.ids[+x];
    home.prefs = await api("preferences", {
      id,
      ...(key === "note"
        ? { note: $("#note").value }
        : { saved: !home.prefs.saved.includes(id), note: $("#note").value }),
    });
    if (key === "note") toast("Note saved");
    else {
      let b = $('[data-do="bookmark:' + x + '"]');
      b.textContent = home.prefs.saved.includes(id) ? "Unsave" : "Bookmark";
    }
    return;
  }
  if (key === "historyAI")
    return aiForm({ payload: await api("analysis/" + exam, {}) }, "history");
  if (key === "coach")
    return aiForm({ payload: await api("coach/" + report.id, {}) }, "coach");
  if (!active) return;
  const i = a.ids.indexOf(s.current);
  switch (key) {
    case "palette": {
      s.hidePalette = !s.hidePalette;
      $(".examBody").classList.toggle("noPalette", s.hidePalette);
      const toggle = $(".paletteToggle");
      toggle.setAttribute("aria-expanded", String(!s.hidePalette));
      toggle.textContent = s.hidePalette ? "‹" : "›";
      persist();
      return;
    }
    case "save":
    case "mark":
      return move(key === "mark");
    case "go":
      if (+x !== i) go(a.ids[+x]);
      return;
    case "backq":
      if (i > 0) go(a.ids[i - 1]);
      return;
    case "nextq":
      if (i + 1 < a.ids.length) go(a.ids[i + 1]);
      return;
    case "fullscreen":
      if (document.fullscreenElement) return document.exitFullscreen();
      return document.documentElement.requestFullscreen();
    case "retryView":
      return drawExam();
    case "fit":
      zoom = 1;
      fitQuestion();
      return;
    case "minus":
    case "plus":
      zoom = Math.min(
        2.5,
        Math.max(0.6, zoom + (key === "plus" ? 0.15 : -0.15)),
      );
      fitQuestion();
      return;
    case "key":
      keypad(x);
      return;
    case "clear":
      visit.changes++;
      delete s.pending[s.current];
      delete s.answers[s.current];
      visit.answer = "";
      drawExam();
      sync();
      return;
    case "help":
      modal(
        "<h2>Test controls</h2><p>Save & Next records a response. Mark for Review & Next saves it for evaluation and flags it. A response left in draft does not count. Clear Response deletes the saved response.</p><p>Correct subsets earn one mark per selected option on multiple-answer questions. Missing and disputed answers are ungraded.</p><p>Keep this tab open. Your clock continues while away. At timeout, the last synced answers are submitted.</p>",
      );
      return;
    case "exit":
      modal(
        "<h2>Leave this attempt?</h2><p>The timer will continue. Resume from your dashboard before the deadline.</p>" +
          btn("Save & exit", "leave", "primary"),
      );
      return;
    case "leave":
      return navigate("overview");
    case "submit":
      return confirmSubmit();
    case "confirm":
      return sync(true);
  }
}
async function submit(form) {
  let data = Object.fromEntries(new FormData(form));
  if (form.id === "login") {
    await api("invite" in data ? "register" : "login", data);
    return navigate(location.hash.slice(1) || "overview", true);
  }
  if (form.id === "account") {
    home.prefs = await api("preferences", {
      id: "account",
      name: data.name,
      picture: pendingPicture,
    });
    render();
    return toast("Profile synced");
  }
  if (form.id === "invite") {
    const result = await api("invite", data);
    home.members = result.members;
    render();
    const join =
      location.origin + "/#join=" + encodeURIComponent(result.invite);
    return modal(
      `<h2>Invitation ready</h2><p>For ${esc(data.email)} only. Expires in 24 hours and works once.</p>
       ${ownerPreview ? "<p>This personal preview cannot be shared. Use the shared deployment for external learners.</p>" : `<p>Send this link privately. They enter their Gmail and choose a personal access code.</p><label>Invitation link<input readonly id="inviteLink" value="${esc(join)}"></label>${btn("Copy invitation link", "copyInvite", "primary full")}`}
       <label>One-time code<input readonly id="inviteCode" value="${esc(result.invite)}"></label>`,
    );
  }
  if (form.id === "keySettings") {
    await updateGeminiKey({ apiKey: validateGeminiKey(data.apiKey) });
    form.reset();
    render();
    return toast("Gemini key saved to your account");
  }
  if (form.id === "rankEntry") {
    const ranks = Array.from({ length: 4 }, (_, i) =>
      data["r" + i] ? Number(data["r" + i]) : null,
    );
    home.prefs = await api("preferences", { id: form.dataset.paper, ranks });
    box.close();
    rankMode = "entered";
    render();
    return toast("Ranks synced");
  }
  if (form.id === "custom") {
    const d = await api("prepare", {
      ...data,
      ai: !!data.ai,
      count: +data.count,
      minutes: +data.minutes,
    });
    if (d.payload) return aiForm(d, "balance");
    return candidate(d);
  }
  if (form.id === "ai") {
    const current = cache;
    const isOpen = () => box.open && current === cache && box.contains(form);
    if ("apiKey" in data) {
      data.apiKey = validateGeminiKey(data.apiKey);
      if (data.remember) {
        await updateGeminiKey({ apiKey: data.apiKey });
        if (!isOpen()) return;
        delete data.apiKey;
        delete data.remember;
        form.querySelector(".keyChoice").innerHTML =
          "<p>Using your saved Gemini key.</p>";
      }
    }
    if (current.mode === "balance") {
      const selection = await api("balance", {
        ...data,
        draft: current.data.draft,
      });
      if (isOpen()) candidate(selection);
      return;
    }
    if (current.mode === "history") {
      const result = await api("analysis/" + exam, {
        ...data,
        confirm: current.data.payload,
      });
      if (!isOpen()) return;
      (home.prefs.advice ??= {})[exam] = result.coach;
      box.close();
      render();
      $(".coachCard").scrollIntoView({ block: "start" });
      return;
    }
    const d = await api("coach/" + report.id, {
      ...data,
      confirm: current.data.payload,
    });
    if (!isOpen()) return;
    report.coach = d.coach;
    box.close();
    reviewPage(report);
    $(".coachCard").scrollIntoView({ block: "start" });
  }
}
async function handle(el, fn) {
  if (el) el.disabled = true;
  try {
    await fn();
  } catch (e) {
    if (e.status === 401 && !$("#login")) {
      stop();
      login();
    }
    toast(e.message);
  } finally {
    if (el) el.disabled = false;
  }
}
document.addEventListener("click", (e) => {
  if (
    active &&
    a.exam === "Main" &&
    e.target.matches("input[type=radio][name=answer]") &&
    e.target.value === (s.pending[s.current] ?? s.answers[s.current])
  ) {
    e.target.checked = false;
    edit("");
    return;
  }
  const b = e.target.closest("[data-do]");
  if (b) handle(b, () => action(b.dataset.do));
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  const button = e.submitter;
  const ai = button && e.target.id === "ai";
  if (ai)
    button.textContent =
      cache.mode === "balance" ? "Selecting questions…" : "Analyzing results…";
  handle(button, () => submit(e.target)).finally(() => {
    if (ai) button.textContent = "Send to Gemini";
  });
});
document.addEventListener("change", (e) =>
  handle(null, async () => {
    const t = e.target;
    if (t.id === "avatarFile") return readPicture(t.files[0]);
    if (t.id === "rankMode") {
      rankMode = t.value;
      return render();
    }
    if (t.dataset.status)
      home.prefs = await api("preferences", {
        id: t.dataset.status,
        status: t.value,
      });
    if (t.name === "exam") $("[name=pattern]").innerHTML = patterns(t.value);
    if (t.name === "answer")
      edit(
        $$("[name=answer]:checked")
          .map((x) => x.value)
          .join(""),
      );
    if (["rf", "sf"].includes(t.id)) {
      filter = $("#rf").value;
      subjectFilter = $("#sf").value;
      reviewPage(report);
    }
  }),
);
document.addEventListener("keydown", (e) => {
  if (!active || box.open || !$("#num")) return;
  if (/^[0-9.-]$/.test(e.key)) keypad(e.key);
  if (e.key === "Backspace") keypad("⌫");
});
window.addEventListener("popstate", () =>
  handle(null, () => navigate(location.hash.slice(1) || "overview", true)),
);
window.addEventListener("online", () => {
  if (active) {
    sync();
    if (!$(".stem")) drawExam();
    warmup(a);
  }
});
window.addEventListener("pagehide", () => {
  if (active) {
    accountTime();
    persist();
  }
});
window.addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});
for (let e of ["blur", "focus", "visibilitychange"])
  window.addEventListener(
    e,
    () => {
      if (active) {
        accountTime();
        if (document.hidden) sync();
      }
    },
    true,
  );
async function boot() {
  const join = location.hash.match(/^#join=([A-Za-z0-9_-]{24})$/)?.[1];
  if (join) window.history.replaceState(null, "", "/");
  config = await api("config");
  const params = new URLSearchParams(location.search),
    code = params.get("code");
  if (code) {
    window.history.replaceState(null, "", "/");
    try {
      await api("exchange", { code });
    } catch (e) {
      toast(e.message);
    }
  }
  try {
    await navigate(location.hash.slice(1) || "overview", true);
    if (join)
      toast("Already signed in. Open the invitation in a signed-out browser.");
  } catch (e) {
    if (e.status === 401) login(!!join, join);
    else {
      toast(e.message);
      await navigate("overview", true);
    }
  }
}
boot().catch((e) => toast(e.message));
