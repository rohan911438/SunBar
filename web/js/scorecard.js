// Read-only view of /solar and /scorecard. All text is set with textContent.
const $ = (s) => document.querySelector(s);
const mw = (v) => (v === null || v === undefined ? "–" : v.toLocaleString("en-GB"));

function row(table, cells) {
  const tr = document.createElement("tr");
  const names = [...document.querySelectorAll(`${table} thead th`)].map((th) => th.textContent);
  for (const [i, c] of cells.entries()) {
    const td = document.createElement("td");
    td.textContent = c;
    td.dataset.label = names[i];          // shown beside the value on narrow screens
    tr.append(td);
  }
  $(`${table} tbody`).append(tr);
}

async function get(path) {
  const r = await fetch(path, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

function chart(days) {
  const svg = $("#chart"), W = 800, H = 260, pad = 36;
  const series = [["mae_served_mw", "#ffb43a"], ["mae_bar_mw", "#7ad7ff"], ["mae_neso_mw", "#8b93a8"]];
  const max = Math.max(1, ...days.flatMap((d) => series.map(([k]) => d[k])));
  const x = (i) => pad + (days.length === 1 ? (W - 2 * pad) / 2 : (i * (W - 2 * pad)) / (days.length - 1));
  const y = (v) => H - pad - (v / max) * (H - 2 * pad);
  const add = (tag, attrs, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    svg.append(n);
  };
  add("line", { x1: pad, x2: W - pad, y1: y(0), y2: y(0), stroke: "#3a4463" });
  add("text", { x: pad, y: y(max) - 8, fill: "#b3b9c9", "font-size": 12 }, `${max} MW`);
  for (const [key, colour] of series) {
    add("polyline", { fill: "none", stroke: colour, "stroke-width": 2.5, points: days.map((d, i) => `${x(i)},${y(d[key])}`).join(" ") });
    days.forEach((d, i) => add("circle", { cx: x(i), cy: y(d[key]), r: 3.5, fill: colour }));
  }
  add("text", { x: x(0), y: H - 10, fill: "#b3b9c9", "font-size": 12 }, days[0].day);
  add("text", { x: x(days.length - 1), y: H - 10, fill: "#b3b9c9", "font-size": 12, "text-anchor": "end" }, days.at(-1).day);
}

const clear = (table) => $(`${table} tbody`).replaceChildren();
const show = (selector, visible) => { $(selector).hidden = !visible; };
const utc = (iso) => iso.slice(0, 16).replace("T", " ");

// When the first outturn of the latest round can be scored: 6 hours after its period ends.
function firstScore(horizons) {
  const first = Math.min(...horizons.map((h) => Date.parse(h.period_end))) + 6 * 3600 * 1000;
  return utc(new Date(first).toISOString());
}

let next = "";
const stale = (d) => d.published_at && Date.now() - Date.parse(d.published_at) > 3600 * 1000;
async function latest() {
  try {
    const d = await get("solar");
    $("#credits").textContent = d.credits.join(" · ");
    clear("#latest");
    show("#latest", Boolean(d.horizons?.length));
    if (!d.horizons?.length) {
      $("#round-note").textContent = d.message || "The latest round is at night, so there is nothing to forecast.";
      return;
    }
    next = firstScore(d.horizons);
    const miners = d.horizons.some((h) => h.source === "miners");
    $("#round-note").textContent = `Round ${d.round}, ${d.miners_seen} miner${d.miners_seen === 1 ? "" : "s"} answered. ` +
      (miners ? "Served from accepted miners." : "No miner has qualified yet, so this is the bar (the corrected public forecast).") +
      (stale(d) ? ` Not live: last published ${utc(d.published_at)} UTC.` : "");
    for (const h of d.horizons) {
      row("#latest", [h.hours_ahead, utc(h.period_start), mw(h.q10_mw), mw(h.q50_mw), mw(h.q90_mw), mw(h.neso_mw),
        mw(h.bar_mw), h.outturn_mw === null ? "not yet" : mw(h.outturn_mw), h.source]);
    }
  } catch {
    $("#round-note").textContent = "The live feed is not running on this host.";
    show("#latest", false);
  }
}

async function daily() {
  const parts = (visible) => ["#chart", ".legend", "#days"].forEach((s) => show(s, visible));
  try {
    const d = await get("scorecard");
    clear("#days");
    $("#chart").replaceChildren();
    parts(d.days.length > 0);
    if (!d.days.length) {
      $("#day-note").textContent = "No day has been scored yet. A period is scored 6 hours after it ends" +
        (next ? `; the latest round's first score is due after ${next} UTC.` : ".");
      return;
    }
    $("#day-note").textContent = `Average error in MW, lower is better. Voided: ${d.voided_items} items, ${d.voided_rounds} rounds.`;
    chart(d.days);
    for (const x of [...d.days].reverse()) {
      row("#days", [x.day, x.items, mw(x.mae_served_mw), mw(x.mae_bar_mw), mw(x.mae_neso_mw), `${x.range_coverage_pct}%`, x.items_from_miners]);
    }
  } catch {
    $("#day-note").textContent = "The scorecard is not running on this host.";
    parts(false);
  }
}

async function refresh() {
  await latest();
  await daily();
  $("#updated").textContent = `Updated ${new Date().toISOString().slice(11, 19)} UTC. Refreshes every minute.`;
}
$("#refresh").addEventListener("click", refresh);
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 60000);
