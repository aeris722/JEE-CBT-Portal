import { animateSystem } from "./solar.js";
const el = (id) => document.getElementById(id);
animateSystem(document.querySelector("canvas"));
// Handwritten illustrative data only. Keep this page offline-capable and independent.
const fictional = {
  Main: [
    [36, 42, 31],
    [44, 37, 45],
    [52, 46, 38],
    [49, 61, 40],
    [55, 59, 48],
    [65, 70, 51],
  ],
  Advanced: [
    [23, 31, 15],
    [29, 22, 25],
    [27, 34, 18],
    [33, 30, 27],
    [40, 39, 24],
    [41, 36, 33],
  ],
};
const subjects = ["Physics", "Chemistry", "Mathematics"],
  colors = ["#a196ff", "#58e3c4", "#ffbb61"];
let exam = "Main";
function sample() {
  const max = exam === "Main" ? 100 : 60;
  const data = fictional[exam],
    i = Number(el("paper").value);
  document
    .querySelectorAll("[data-exam]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.exam === exam)),
    );
  const sum = (row) => row.reduce((a, b) => a + b, 0);
  const delta = i ? sum(data[i]) - sum(data[i - 1]) : 0;
  el("split").innerHTML =
    `<b>${sum(data[i])}<small> / ${max * 3}</small></b><p>${i ? (delta > 0 ? "+" : "") + delta + " marks since paper " + i : "First sample paper"}</p>${subjects.map((subject, k) => `<div><span>${subject}</span><strong>${data[i][k]} / ${max}</strong></div>`).join("")}`;
  const x = (j) => 60 + j * 104,
    y = (n) => 225 - (200 * n) / max;
  el("trends").innerHTML =
    `<svg viewBox="0 0 625 270" role="img" aria-label="Fictional subject trends across six JEE ${exam} practice papers">
 ${[0, 0.25, 0.5, 0.75, 1].map((p) => `<path stroke="#ffffff24" stroke-dasharray="4 4" d="M47 ${y(p * max)}H610"/><text x="36" y="${y(p * max) + 5}">${p * max}</text>`).join("")}
 <path d="M${x(i)} 18V230" stroke="#fff8"/>
 ${subjects.map((subject, k) => `<polyline fill="none" stroke="${colors[k]}" stroke-width="3" points="${data.map((r, j) => x(j) + "," + y(r[k])).join(" ")}"/>${data.map((r, j) => `<circle cx="${x(j)}" cy="${y(r[k])}" r="${i === j ? 6 : 4}" fill="${colors[k]}"><title>${subject} · ${r[k]} marks</title></circle>`).join("")}`).join("")}
 ${data.map((_, j) => `<text x="${x(j) + 23}" y="255">Paper ${j + 1}</text>`).join("")}</svg>`;
}
fictional.Main.forEach((_, i) =>
  el("paper").add(new Option("Paper " + (i + 1), i)),
);
el("paper").value = 5;
el("paper").onchange = sample;
document.querySelectorAll("[data-exam]").forEach(
  (b) =>
    (b.onclick = () => {
      exam = b.dataset.exam;
      sample();
    }),
);
sample();
const count = el("count"),
  minutes = el("minutes"),
  presets = document.querySelectorAll("[data-count]");
let ends = 0,
  paused = 0;
const fmt = (n) =>
  [Math.floor(n / 3600), Math.floor(n / 60) % 60, n % 60]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
function update() {
  if (!el("pace").checkValidity()) {
    el("clock").value = "--:--:--";
    el("paceInfo").textContent = "Enter whole numbers within range.";
    return;
  }
  const duration = +minutes.value * 60,
    number = +count.value;
  const remaining = ends
    ? Math.max(0, Math.ceil((ends - Date.now()) / 1000))
    : paused || duration;
  const fraction = 1 - remaining / duration;
  el("clock").value = fmt(remaining);
  el("progress").value = fraction;
  el("paceInfo").textContent =
    remaining === 0
      ? "Time is up. Review your answers."
      : ends || paused
        ? "Target question " +
          Math.min(number, Math.floor(fraction * number) + 1) +
          " of " +
          number
        : fmt(Math.round(duration / number)) + " per question on average";
  if (remaining === 0) {
    ends = 0;
    paused = 0;
    el("start").textContent = "Restart";
  }
  for (const field of [count, minutes, ...presets])
    field.disabled = !!(ends || paused);
}
function reset() {
  ends = 0;
  paused = 0;
  el("start").textContent = "Start timer";
  update();
}
el("reset").onclick = reset;
el("pace").oninput = reset;
el("pace").onsubmit = (e) => {
  e.preventDefault();
  if (ends) {
    paused = Math.max(1, Math.ceil((ends - Date.now()) / 1000));
    ends = 0;
  } else {
    ends = Date.now() + (paused || +minutes.value * 60) * 1000;
    paused = 0;
  }
  el("start").textContent = ends ? "Pause" : "Resume";
  update();
};
for (const button of presets)
  button.onclick = () => {
    count.value = button.dataset.count;
    minutes.value = button.dataset.time;
    reset();
  };
setInterval(() => {
  if (ends) update();
}, 300);
update();
