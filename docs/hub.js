import { animateSystem } from "./solar.js";
const el = (id) => document.getElementById(id);
animateSystem(document.querySelector("canvas"));
const launch = el("launch");
const valid = (value) =>
  /^https:\/\/[a-z0-9-]+--3000--preview\.chatgpt\.site\/?$/.test(value);
function configure() {
  const target = location.hash.slice(1);
  launch.href = valid(target) ? target : "#workspace";
  el("workspace").open = target === "workspace";
  if (valid(target)) el("address").value = target;
}
window.addEventListener("hashchange", configure);
configure();
launch.addEventListener("click", (event) => {
  if (!valid(launch.getAttribute("href"))) {
    event.preventDefault();
    el("workspace").open = true;
    el("address").focus();
  }
});
el("connect").onsubmit = (e) => {
  e.preventDefault();
  const address = el("address");
  if (!valid(address.value)) {
    address.setCustomValidity(
      "Use your original HTTPS Cloud preview link for port 3000.",
    );
    address.reportValidity();
    return;
  }
  location.hash = address.value;
  configure();
  launch.focus();
};
el("address").oninput = (e) => e.target.setCustomValidity("");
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
