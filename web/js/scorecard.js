// Read-only view of /solar and /scorecard. All text is set with textContent.
const $ = (s) => document.querySelector(s);
const mw = (v) => (v === null || v === undefined ? "–" : v.toLocaleString("en-GB"));

function row(table, cells) {
  const tr = document.createElement("tr");
  for (const c of cells) {
    const td = document.createElement("td");
    td.textContent = c;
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

async function latest() {
  try {
    const d = await get("solar");
    $("#credits").textContent = d.credits.join(" · ");
    if (!d.horizons?.length) {
      $("#round-note").textContent = d.message || "No daylight items in the latest round.";
      return;
    }
    const miners = d.horizons.some((h) => h.source === "miners");
    $("#round-note").textContent = `Round ${d.round}, ${d.miners_seen} miner(s) answered. ` +
      (miners ? "Served from accepted miners." : "No miner qualifies yet, so this is the bar (corrected NESO).");
    for (const h of d.horizons) {
      row("#latest", [h.hours_ahead, h.period_start.slice(0, 16).replace("T", " "), mw(h.q10_mw), mw(h.q50_mw), mw(h.q90_mw),
        mw(h.neso_mw), mw(h.bar_mw), mw(h.outturn_mw), h.source]);
    }
  } catch {
    $("#round-note").textContent = "The live feed is not running on this host.";
  }
}

async function daily() {
  try {
    const d = await get("scorecard");
    if (!d.days.length) {
      $("#day-note").textContent = "No day has settled yet. Outturns are scored 6 hours after each period.";
      $("#chart").remove();
      return;
    }
    $("#day-note").textContent = `Mean absolute error in MW. Voided: ${d.voided_items} items, ${d.voided_rounds} rounds.`;
    chart(d.days);
    for (const x of [...d.days].reverse()) {
      row("#days", [x.day, x.items, mw(x.mae_served_mw), mw(x.mae_bar_mw), mw(x.mae_neso_mw), `${x.range_coverage_pct}%`, x.items_from_miners]);
    }
  } catch {
    $("#day-note").textContent = "The scorecard is not running on this host.";
    $("#chart").remove();
  }
}

latest();
daily();
