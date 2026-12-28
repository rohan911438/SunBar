// Page behaviour. Every number shown comes from data/results.json (built from results/) or the feed.
const $ = (s) => document.querySelector(s);
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

const toggle = $(".menu-toggle"), menu = $("#menu");
toggle.addEventListener("click", () => {
  const open = menu.classList.toggle("open");
  toggle.setAttribute("aria-expanded", String(open));
});
menu.addEventListener("click", (e) => {
  if (e.target.tagName === "A") { menu.classList.remove("open"); toggle.setAttribute("aria-expanded", "false"); }
});

const motion = $("#motion");
if (still) motion.remove();                     // nothing moves on its own with reduced motion
else motion.addEventListener("click", () => {
  const paused = document.documentElement.classList.toggle("paused");
  motion.setAttribute("aria-pressed", String(paused));
  motion.textContent = paused ? "Play motion" : "Pause motion";
  dispatchEvent(new CustomEvent("sunbar:motion", { detail: { paused } }));
});
addEventListener("click", (e) => {
  if (menu.classList.contains("open") && !e.target.closest(".nav")) {
    menu.classList.remove("open");
    toggle.setAttribute("aria-expanded", "false");
  }
});
addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || !menu.classList.contains("open")) return;
  menu.classList.remove("open");
  toggle.setAttribute("aria-expanded", "false");
  toggle.focus();
});

$("#copy").addEventListener("click", async (e) => {
  try {
    await navigator.clipboard.writeText($("#cmd").textContent);
    e.target.textContent = "Copied";
  } catch {
    e.target.textContent = "Select and copy";
  }
  setTimeout(() => { e.target.textContent = "Copy"; }, 2000);
});

const see = new IntersectionObserver((entries) => {
  for (const e of entries) {
    if (e.target.matches(".steps li")) e.target.classList.toggle("on", e.isIntersecting);
    else if (e.isIntersecting) e.target.classList.add("seen");
  }
}, { rootMargin: "0px 0px -30% 0px" });
document.querySelectorAll(".panel h2, .panel .lede, .cta h2").forEach((el) => { el.classList.add("reveal"); see.observe(el); });
document.querySelectorAll(".steps li").forEach((el) => see.observe(el));

// Where am I: a progress line and the current section in the menu.
const bar = $("#progress");
const progress = () => {
  const room = document.documentElement.scrollHeight - innerHeight;
  bar.style.transform = `scaleX(${room > 0 ? Math.min(1, scrollY / room) : 0})`;
};
addEventListener("scroll", progress, { passive: true });
progress();
const links = new Map([...menu.querySelectorAll('a[href^="#"]')].map((a) => [a.getAttribute("href").slice(1), a]));
const here = new IntersectionObserver((entries) => {
  for (const e of entries) {
    const link = links.get(e.target.id);
    if (e.isIntersecting) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}, { rootMargin: "-45% 0px -50% 0px" });
links.forEach((_, id) => here.observe(document.getElementById(id)));

// A round closes at :15 and :45 past every hour (UTC), 15 minutes before its boundary.
function tick() {
  const now = Math.floor(Date.now() / 1000);
  let close = Math.floor(now / 1800) * 1800 + 900;
  if (close <= now) close += 1800;
  const left = close - now;
  $("#countdown").textContent = `${Math.floor(left / 60)} min ${String(left % 60).padStart(2, "0")} s`;
}
tick();
setInterval(tick, 1000);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function drawBars(mae) {
  const rows = [["Public forecast (NESO)", mae.neso], ["The bar (corrected)", mae.bar], ["Reference model", mae.model]];
  const max = Math.max(...rows.map((r) => r[1]));
  const box = $("#bars");
  const fills = rows.map(([label, value]) => {
    const row = el("div", "bar-row"), track = el("div", "track"), fill = el("div", "fill");
    track.append(fill);
    row.append(el("span", "label", label), track, el("span", "value", `${Math.round(value)} MW`));
    box.append(row);
    return [fill, (100 * value) / max];
  });
  const grow = () => fills.forEach(([f, w]) => { f.style.width = `${w}%`; });
  if (still) return grow();
  new IntersectionObserver((e, o) => { if (e[0].isIntersecting) { grow(); o.disconnect(); } }).observe(box);
}

function drawCards(attacks) {
  const box = $("#cards");
  for (const a of attacks) {
    const card = el("li", a.share_pct >= 2 && !a.honest ? "paid" : "");
    card.append(el("div", "share", `${a.share_pct}%`), el("h3", "", a.name), el("p", "", a.detail));
    card.addEventListener("pointermove", (e) => {
      if (still) return;
      const r = card.getBoundingClientRect();
      card.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - 0.5) * 14}deg`);
      card.style.setProperty("--rx", `${((e.clientY - r.top) / r.height - 0.5) * -14}deg`);
    });
    card.addEventListener("pointerleave", () => { card.style.removeProperty("--rx"); card.style.removeProperty("--ry"); });
    box.append(card);
  }
}

fetch("data/results.json").then((r) => r.json()).then((d) => {
  drawBars(d.mae_1h);
  drawCards(d.attacks);
  $("#gain").textContent = `The model is ${Math.round(d.mae_1h.bar - d.mae_1h.model)} MW closer to the truth than the bar, and ${Math.round(d.mae_1h.neso - d.mae_1h.model)} MW closer than the public forecast.`;
  $("#mark").textContent = `Skill beyond the bar: ${d.skill.min}% to ${d.skill.max}%. Our own pass mark, set in advance, is ${d.skill.pass_mark}%, so it is ${d.skill.max >= d.skill.pass_mark ? "met" : "not met yet"}. 2025 had been looked at before this run.`;
}).catch(() => { $("#mark").textContent = "Results file not available."; });

const set = (key, text) => { $(`#ticker [data-t="${key}"]`).textContent = text; };
async function feed() {
  try {
    const r = await fetch("solar", { headers: { Accept: "application/json" } });
    if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    const h = d.horizons?.[0];
    if (!h) { set("state", "waiting for a daylight round"); return; }
    const old = d.published_at && Date.now() - Date.parse(d.published_at) > 3600 * 1000;
    set("state", old ? `round ${d.round}, not live` : `round ${d.round}`);
    set("when", `GB solar, ${h.period_start.slice(11, 16)} UTC`);
    set("mw", `${h.q50_mw.toLocaleString("en-GB")} MW (${h.q10_mw.toLocaleString("en-GB")}–${h.q90_mw.toLocaleString("en-GB")})`);
    set("source", h.source === "miners" ? `${h.miners_used} miner(s)` : "the bar (no miner qualifies)");
  } catch {
    set("state", "not running on this host");
  }
}
feed();
setInterval(feed, 60000);
