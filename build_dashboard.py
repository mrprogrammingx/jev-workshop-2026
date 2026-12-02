"""Build dashboard.html from versions/ and runs/ (AGENT-BRIEF.md section 7).

    python3 build_dashboard.py

One static file, all data inlined, no external scripts or fonts. run.py calls
this automatically after every saved run. Never reads final.csv.
Cascade results are shown if cascade.py has written cascade/cascade_<split>.json.
"""

import glob
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "dashboard.html")
VALUE_LIMIT = 0.08  # USD per 1,000 decisions for the Best value award
ROW_POINTS = 0.5    # one train row = 0.5 accuracy points


def _load(pattern):
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, pattern))):
        with open(p, encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def noise_points(runs):
    """Largest accuracy gap (points) between two runs of the same version on the
    same split. At least one row (0.5 points) when nothing has been repeated."""
    groups = {}
    for r in runs:
        groups.setdefault((r["version"], r["split"]), []).append(r["accuracy"] * 100)
    gaps = [max(v) - min(v) for v in groups.values() if len(v) > 1]
    return max(gaps + [ROW_POINTS]), bool(gaps)


def build():
    versions = {v["id"]: v for v in _load("versions/v*.json")}
    runs = _load("runs/r*.json")
    cascades = _load("cascade/cascade_*.json")
    noise, measured = noise_points(runs)

    slim = []
    for r in runs:
        v = versions.get(r["version"], {})
        engine = r.get("engine") or v.get("engine", "jev")
        slim.append({
            "id": r["id"], "version": r["version"], "split": r["split"],
            "engine": engine,
            "model": r.get("model") or v.get("model") or v.get("agent_model") or "",
            "version_comment": v.get("comment", ""), "comment": r.get("comment", ""),
            "accuracy": r["accuracy"], "macro_f1": r["macro_f1"], "n": r["n"],
            "failed": r.get("failed", 0), "cost_usd": r.get("cost_usd", 0.0),
            "cost_per_1000": r.get("cost_per_1000", 0.0),
            "cost_is_estimate": bool(r.get("cost_is_estimate", False)),
            "created_at": r.get("created_at", ""),
            "confusion": r.get("confusion", {}),
            "preds": [{"id": p["id"], "text": p.get("text", ""), "label": p["label"],
                       "pred": p.get("pred"), "confidence": p.get("confidence")}
                      for p in r.get("predictions", [])],
        })

    train = [r for r in slim if r["split"] == "train"]
    test = [r for r in slim if r["split"] == "test"]
    pick = lambda rs: max(rs, key=lambda r: (r["accuracy"], -r["cost_per_1000"], r["id"])) if rs else None
    best_train, best_test = pick(train), pick(test)
    latest = slim[-1] if slim else None
    labels = []
    for r in runs:
        for k in r.get("confusion", {}):
            if k not in labels:
                labels.append(k)

    data = {
        "runs": slim, "noise": noise, "noise_measured": measured,
        "best_train": best_train["id"] if best_train else None,
        "best_test": best_test["id"] if best_test else None,
        "latest": latest["id"] if latest else None,
        "labels": labels, "cascades": cascades, "value_limit": VALUE_LIMIT,
        "total_spent": sum(r["cost_usd"] for r in slim),
        "any_estimate": any(r["cost_is_estimate"] for r in slim),
    }
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = TEMPLATE.replace("/*DATA*/null", blob)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    return OUT


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Banking intents: experiment dashboard</title>
<style>
:root {
  color-scheme: light;
  --surface-0: #f6f5f2; --surface-1: #fcfcfb; --border: #e2e0da; --grid: #ecebe6;
  --text-primary: #0b0b0b; --text-secondary: #52514e; --text-muted: #8a8984;
  --series-1: #2a78d6; --series-2: #eb6834; --band: rgba(42,120,214,0.12);
  --good-text: #006300; --good-bg: #e3f3e3; --warn-bg: #fdf1dc; --warn-text: #7a5200;
  --hl-best: #e8f1fc; --hl-latest: #fdf0ea;
  --seq-rgb: 42,120,214; --err-rgb: 235,104,52;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --surface-0: #121211; --surface-1: #1a1a19; --border: #33332f; --grid: #2a2a27;
    --text-primary: #f0efec; --text-secondary: #c3c2b7; --text-muted: #8f8e86;
    --series-1: #3987e5; --series-2: #d95926; --band: rgba(57,135,229,0.18);
    --good-text: #7fd67f; --good-bg: #1d301d; --warn-bg: #3a2d12; --warn-text: #f3c56b;
    --hl-best: #1c2a3d; --hl-latest: #3a2219;
    --seq-rgb: 57,135,229; --err-rgb: 217,89,38;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--surface-0); color: var(--text-primary);
  font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 28px 20px 60px; }
h1 { font-size: 24px; margin: 0 0 4px; }
h2 { font-size: 18px; margin: 0 0 2px; }
h3 { font-size: 15px; margin: 18px 0 6px; }
.sub { color: var(--text-secondary); margin: 0 0 14px; font-size: 14px; }
.how { color: var(--text-secondary); font-size: 13px; margin: 6px 0 0; }
section, details { background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px;
  padding: 18px 20px; margin: 16px 0; }
details > summary { cursor: pointer; font-weight: 600; font-size: 17px; list-style: none; }
details > summary::before { content: "▸ "; color: var(--text-muted); }
details[open] > summary::before { content: "▾ "; }
details > summary .hint { font-weight: 400; color: var(--text-secondary); font-size: 14px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin: 14px 0 12px; }
.tile { background: var(--surface-0); border-radius: 8px; padding: 14px 16px; }
.tile .k { color: var(--text-secondary); font-size: 13px; }
.tile .v { font-size: 34px; font-weight: 650; line-height: 1.15; margin: 4px 0 2px; font-variant-numeric: tabular-nums; }
.tile .v.na { font-size: 20px; font-weight: 600; color: var(--text-muted); padding: 8px 0 6px; }
.tile .s { color: var(--text-muted); font-size: 12.5px; }
.headline { font-size: 16px; margin: 4px 0 0; }
.pill { display: inline-block; font-size: 11.5px; font-weight: 600; padding: 1px 7px; border-radius: 99px; margin-left: 4px; vertical-align: 1px; }
.pill.best { background: var(--series-1); color: #fff; }
.pill.latest { background: var(--series-2); color: #fff; }
.pill.ok { background: var(--good-bg); color: var(--good-text); }
.pill.no { background: var(--warn-bg); color: var(--warn-text); }
table { border-collapse: collapse; width: 100%; font-size: 13.5px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--grid); vertical-align: top; }
th { color: var(--text-secondary); font-weight: 600; font-size: 12.5px; }
th small { display: block; font-weight: 400; color: var(--text-muted); }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tr.muted td { color: var(--text-muted); }
tr.best td { background: var(--hl-best); color: var(--text-primary); }
tr.latest td { background: var(--hl-latest); color: var(--text-primary); }
.scroll { overflow-x: auto; }
svg text { fill: var(--text-secondary); font-size: 13px; }
.axis line, .axis path { stroke: var(--border); }
.gridline { stroke: var(--grid); }
.legend { display: flex; gap: 16px; font-size: 13px; color: var(--text-secondary); margin: 8px 0 0; flex-wrap: wrap; }
.legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 6px; }
.legend i.band { height: 10px; background: var(--band); }
#tip { position: fixed; pointer-events: none; background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-size: 12.5px; max-width: 320px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.15); display: none; z-index: 10; }
select { font: inherit; padding: 5px 8px; border-radius: 6px; border: 1px solid var(--border); background: var(--surface-0); color: var(--text-primary); }
.cm td, .cm th { text-align: center; padding: 4px; min-width: 34px; border: 2px solid var(--surface-1); }
.cm th.rowh { text-align: right; white-space: nowrap; }
.cm th.colh { writing-mode: vertical-rl; transform: rotate(180deg); white-space: nowrap; font-weight: 500; height: 190px; vertical-align: bottom; text-align: left; }
.cm td { border-radius: 4px; font-variant-numeric: tabular-nums; }
.bar { display: inline-block; height: 8px; border-radius: 0 4px 4px 0; background: var(--series-1); vertical-align: middle; }
.empty { color: var(--text-muted); font-style: italic; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
@media (max-width: 800px) { .grid2 { grid-template-columns: 1fr; } }
code { font-size: 12.5px; }
#pairs td:nth-child(-n+2), #worst td:nth-child(3), #worst td:nth-child(4), #calib td:first-child, #calib th { white-space: nowrap; }
#pairs td:last-child, #worst td:nth-child(2) { min-width: 280px; }
</style>
</head>
<body>
<main>
  <h1>Sorting banking support messages: how are we doing?</h1>
  <p class="sub" id="updated"></p>

  <section id="summary">
    <h2>Summary</h2>
    <div class="tiles" id="tiles"></div>
    <p class="headline" id="headline"></p>
  </section>

  <section>
    <h2>Every run so far</h2>
    <p class="sub">Each row is one try. Blue row = best try on the practice (train) set. Orange row = the latest try. Grey rows are older tries.</p>
    <div class="scroll"><table id="runs"></table></div>
  </section>

  <section>
    <h2>How often it's right, run after run</h2>
    <div id="chart"></div>
    <div class="legend" id="legend"></div>
    <p class="how" id="chartHow"></p>
  </section>

  <details id="detailsRun">
    <summary>Look inside one run <span class="hint">— what it mixes up, its worst mistakes, how far to trust its confidence</span></summary>
    <p style="margin:14px 0 4px">Run: <select id="pick"></select></p>
    <p class="sub" id="pickInfo"></p>

    <h3>What it mixes up (confusion table)</h3>
    <div class="scroll"><table class="cm" id="cm"></table></div>
    <p class="how">Each row is the real intent, each column is what the model said. Blue on the diagonal = right answers; orange off the diagonal = mistakes. Darker = more messages.</p>

    <h3>Most common mix-ups</h3>
    <div class="scroll"><table id="pairs"></table></div>

    <h3>The 15 worst mistakes</h3>
    <p class="how" style="margin-top:0">Wrong answers the model was most sure about, most sure first. These teach the most.</p>
    <div class="scroll"><table id="worst"></table></div>

    <h3>Can we trust its confidence? (calibration)</h3>
    <div id="calib"></div>
    <p class="how">Messages are grouped by how sure the model said it was. If confidence is honest, the "how often it's right" column rises as you go down. Groups where it is low are the ones worth sending to the second-opinion agent.</p>
  </details>

  <details id="detailsCascade">
    <summary>Two-step setup: cheap model first, agent for the unsure ones <span class="hint">— accuracy vs. cost</span></summary>
    <div id="cascade"></div>
  </details>
</main>
<div id="tip"></div>

<script>
const D = /*DATA*/null;
const $ = (id) => document.getElementById(id);
const pct = (x, d = 1) => (x * 100).toFixed(d) + "%";
const money = (x) => "$" + (x < 0.01 ? x.toFixed(4) : x < 1 ? x.toFixed(3) : x.toFixed(2));
const byId = Object.fromEntries(D.runs.map(r => [r.id, r]));
const engineName = (r) => r.engine === "jev" ? "Jev" + (r.model ? " (" + r.model + ")" : "")
  : r.engine === "agent" ? "Blind agent" + (r.model ? " (" + r.model + ")" : "")
  : r.engine === "cascade" ? "Jev → blind agent" : r.engine;
const costText = (r) => (r.cost_is_estimate ? "≈ " : "") + money(r.cost_per_1000) + (r.cost_is_estimate ? " (est.)" : "");
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v; else if (k === "style") e.style.cssText = v; else e.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) e.append(k instanceof Node ? k : String(k));
  return e;
}
const tip = $("tip");
function showTip(ev, lines) {
  tip.replaceChildren(...lines.map((l, i) => el("div", i === 0 ? { style: "font-weight:600" } : {}, l)));
  tip.style.display = "block";
  const x = Math.min(ev.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
  const y = Math.min(ev.clientY + 14, window.innerHeight - tip.offsetHeight - 8);
  tip.style.left = x + "px"; tip.style.top = y + "px";
}
const hideTip = () => { tip.style.display = "none"; };

// ---------- summary
(function summary() {
  const latest = D.latest ? byId[D.latest] : null;
  $("updated").textContent = latest ? "Last updated after run " + latest.id + " (" + latest.created_at.replace("T", " ").slice(0, 16) + ")." : "No runs yet.";
  const bt = D.best_test ? byId[D.best_test] : null, br = D.best_train ? byId[D.best_train] : null;
  const head = bt || br;
  const tiles = [
    ["Best result on the check (test) set", bt ? pct(bt.accuracy) : "not checked yet",
      bt ? "how often it's right · " + bt.version + ", run " + bt.id : "we only check once a version looks good on train"],
    ["Its cost per 1,000 messages", head ? costText(head) : "—",
      head ? (head.cost_per_1000 <= D.value_limit ? "under the $0.08 Best value limit" : "over the $0.08 Best value limit") : ""],
    ["Best result on the practice (train) set", br ? pct(br.accuracy) : "—",
      br ? "how often it's right · " + br.version + " · noise ±" + D.noise.toFixed(1) + " pts" : ""],
    ["Runs so far", String(D.runs.length), "total spent " + money(D.total_spent) + (D.any_estimate ? " (part estimated)" : "") + " of $2.00"],
  ];
  $("tiles").replaceChildren(...tiles.map(([k, v, s]) => el("div", { class: "tile" }, el("div", { class: "k" }, k), el("div", { class: /\d/.test(v) ? "v" : "v na" }, v), el("div", { class: "s" }, s))));
  if (!head) { $("headline").textContent = "Nothing has run yet."; return; }
  const v = head.version_comment ? " (" + head.version_comment.split(":")[0] + ")" : "";
  let s = "Best so far: version " + head.version + v + ", right " + pct(br.accuracy) + " of the time on the practice set";
  if (bt) s += " and " + pct(bt.accuracy) + " on the check set";
  s += ", for " + costText(head) + " per 1,000 messages" + (head.cost_per_1000 <= D.value_limit ? " — within the Best value limit." : ".");
  $("headline").textContent = s;
})();

// ---------- runs table
(function runsTable() {
  const t = $("runs");
  const hdr = el("tr", {},
    el("th", {}, "Run"), el("th", {}, "Version"), el("th", {}, "Who answered"), el("th", {}, "Set"),
    el("th", { style: "min-width:280px" }, "What changed / why"),
    el("th", { class: "num" }, "Right", el("small", {}, "accuracy")),
    el("th", { class: "num" }, "Fair to all intents", el("small", {}, "macro-F1")),
    el("th", { class: "num" }, "Cost per 1,000", el("small", {}, "≈ = estimate")),
    el("th", { class: "num" }, "Failed"));
  t.append(el("thead", {}, hdr));
  const tb = el("tbody");
  for (const r of [...D.runs].reverse()) {
    const isBest = r.id === D.best_train, isLatest = r.id === D.latest, isBestTest = r.id === D.best_test;
    const cls = isBest ? "best" : isLatest ? "latest" : (isBestTest ? "" : "muted");
    const what = el("td", {}, r.version_comment);
    if (r.comment) what.append(el("div", { style: "color:var(--text-muted);font-size:12.5px" }, "run: " + r.comment));
    tb.append(el("tr", { class: cls },
      el("td", {}, r.id, isBest ? el("span", { class: "pill best" }, "best") : null, isLatest ? el("span", { class: "pill latest" }, "latest") : null),
      el("td", {}, r.version), el("td", {}, engineName(r)),
      el("td", {}, r.split === "train" ? "train (practice)" : r.split === "test" ? "test (check)" : r.split),
      what,
      el("td", { class: "num" }, pct(r.accuracy)), el("td", { class: "num" }, r.macro_f1.toFixed(3)),
      el("td", { class: "num" }, costText(r)), el("td", { class: "num" }, String(r.failed))));
  }
  t.append(tb);
})();

// ---------- accuracy over runs
(function chart() {
  const runs = D.runs;
  if (!runs.length) { $("chart").append(el("p", { class: "empty" }, "No runs yet.")); return; }
  const W = 820, H = 300, m = { l: 56, r: 56, t: 18, b: 40 };
  const accs = runs.map(r => r.accuracy * 100);
  const best = D.best_train ? byId[D.best_train].accuracy * 100 : null;
  let lo = Math.min(...accs, best != null ? best - D.noise : 100), hi = Math.max(...accs, best != null ? best + D.noise : 0);
  lo = Math.max(0, Math.floor((lo - 3) / 5) * 5); hi = Math.min(100, Math.ceil((hi + 2) / 5) * 5);
  if (hi - lo < 10) { lo = Math.max(0, hi - 10); }
  const n = runs.length;
  const x = (i) => m.l + (n === 1 ? (W - m.l - m.r) / 2 : i * (W - m.l - m.r) / (n - 1));
  const y = (v) => m.t + (hi - v) / (hi - lo) * (H - m.t - m.b);
  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, a = {}, txt) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; return e; };
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": "How often it's right, per run, for train and test" });
  for (let v = lo; v <= hi; v += 5) {
    svg.append(s("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }));
    svg.append(s("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }, v + "%"));
  }
  svg.append(s("text", { x: 14, y: (m.t + H - m.b) / 2, transform: `rotate(-90 14 ${(m.t + H - m.b) / 2})`, "text-anchor": "middle" }, "how often it's right"));
  svg.append(s("text", { x: (m.l + W - m.r) / 2, y: H - 6, "text-anchor": "middle" }, "runs, oldest → newest"));
  if (best != null) {
    svg.append(s("rect", { x: m.l, width: W - m.l - m.r, y: y(Math.min(hi, best + D.noise)), height: Math.max(1, y(Math.max(lo, best - D.noise)) - y(Math.min(hi, best + D.noise))), fill: "var(--band)" }));
    svg.append(s("text", { x: m.l + 6, y: y(Math.min(hi, best + D.noise)) - 5 }, "best train result ± noise"));
  }
  const every = Math.max(1, Math.ceil(n / 12));
  runs.forEach((r, i) => { if (i % every === 0 || i === n - 1) svg.append(s("text", { x: x(i), y: H - m.b + 16, "text-anchor": "middle" }, r.id)); });
  const series = [["train", "var(--series-1)", "train (practice)"], ["test", "var(--series-2)", "test (check)"]];
  for (const [split, color, name] of series) {
    const pts = runs.map((r, i) => [r, i]).filter(([r]) => r.split === split);
    if (!pts.length) continue;
    if (pts.length > 1) svg.append(s("polyline", { points: pts.map(([r, i]) => x(i) + "," + y(r.accuracy * 100)).join(" "), fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round" }));
    for (const [r, i] of pts) {
      const hl = r.id === D.best_train || r.id === D.latest || r.id === D.best_test;
      const c = s("circle", { cx: x(i), cy: y(r.accuracy * 100), r: hl ? 6 : 4, fill: color, stroke: "var(--surface-1)", "stroke-width": 2, opacity: hl ? 1 : 0.55 });
      svg.append(c);
      const hit = s("circle", { cx: x(i), cy: y(r.accuracy * 100), r: 14, fill: "transparent", style: "cursor:pointer" });
      hit.addEventListener("mousemove", (ev) => showTip(ev, [r.id + " · " + r.version + " · " + name, "right " + pct(r.accuracy) + " · macro-F1 " + r.macro_f1.toFixed(3), "cost per 1,000: " + costText(r), r.version_comment]));
      hit.addEventListener("mouseleave", hideTip);
      hit.addEventListener("click", () => { $("pick").value = r.id; renderRun(r.id); $("detailsRun").open = true; $("detailsRun").scrollIntoView({ behavior: "smooth" }); });
      svg.append(hit);
    }
    const [lr, li] = pts[pts.length - 1];
    svg.append(s("text", { x: x(li), y: y(lr.accuracy * 100) + 22, "text-anchor": li === n - 1 ? "end" : "middle", style: "font-weight:600" }, name.split(" ")[0]));
  }
  $("chart").append(svg);
  $("legend").append(
    el("span", {}, el("i", { style: "background:var(--series-1)" }), "train (practice set, used for tuning)"),
    el("span", {}, el("i", { style: "background:var(--series-2)" }), "test (check set, only to confirm)"),
    el("span", {}, el("i", { class: "band" }), "noise band: best train result ± " + D.noise.toFixed(1) + " points" + (D.noise_measured ? " (measured by repeating a run)" : " (one row; not measured yet)")));
  $("chartHow").textContent = "Higher is better. A new train point inside the shaded band is not a real improvement: the same version can move that much by chance. Hover a point for details, click it to look inside that run.";
})();

// ---------- one run
const BUCKETS = [[0, .5, "below 0.5"], [.5, .7, "0.5 – 0.7"], [.7, .8, "0.7 – 0.8"], [.8, .9, "0.8 – 0.9"], [.9, .95, "0.9 – 0.95"], [.95, .99, "0.95 – 0.99"], [.99, 1.0001, "0.99 and above"]];
function renderRun(id) {
  const r = byId[id];
  $("pickInfo").textContent = r.version + " on " + r.split + " · " + engineName(r) + " · right " + pct(r.accuracy) + " · " + r.version_comment;
  // confusion
  const labs = D.labels.slice();
  const hasFailed = Object.values(r.confusion).some(row => row["(failed)"]);
  const cols = hasFailed ? labs.concat(["(failed)"]) : labs;
  const cm = $("cm"); cm.replaceChildren();
  cm.append(el("tr", {}, el("th", { class: "rowh" }, "real ↓ / said →"), ...cols.map(c => el("th", { class: "colh" }, c))));
  for (const t of labs) {
    const row = r.confusion[t] || {};
    const tot = Object.values(row).reduce((a, b) => a + b, 0) || 1;
    const tr = el("tr", {}, el("th", { class: "rowh" }, t));
    for (const c of cols) {
      const v = row[c] || 0, share = v / tot;
      const rgb = c === t ? "var(--seq-rgb)" : "var(--err-rgb)";
      const td = el("td", { style: v ? `background:rgba(${rgb},${0.12 + 0.88 * share});color:${share > 0.5 ? "#fff" : "var(--text-primary)"}` : "color:var(--text-muted)" }, v ? String(v) : "·");
      td.addEventListener("mousemove", (ev) => showTip(ev, [v + " message" + (v === 1 ? "" : "s"), "real: " + t, "model said: " + c]));
      td.addEventListener("mouseleave", hideTip);
      tr.append(td);
    }
    cm.append(tr);
  }
  // pairs
  const pairs = [];
  for (const [t, row] of Object.entries(r.confusion)) for (const [p, c] of Object.entries(row)) if (p !== t && c) pairs.push([t, p, c]);
  pairs.sort((a, b) => b[2] - a[2]);
  const pt = $("pairs"); pt.replaceChildren(el("tr", {}, el("th", {}, "Real intent"), el("th", {}, "Model said"), el("th", { class: "num" }, "How many"), el("th", {}, "Example")));
  for (const [t, p, c] of pairs.slice(0, 5)) {
    const ex = r.preds.find(q => q.label === t && (q.pred || "(failed)") === p);
    pt.append(el("tr", {}, el("td", {}, t), el("td", {}, p), el("td", { class: "num" }, String(c)), el("td", {}, ex ? "“" + ex.text + "”" : "")));
  }
  if (!pairs.length) pt.append(el("tr", {}, el("td", { colspan: 4, class: "empty" }, "No mistakes.")));
  // worst
  const wrong = r.preds.filter(q => q.pred !== q.label).sort((a, b) => (b.confidence || 0) - (a.confidence || 0)).slice(0, 15);
  const wt = $("worst"); wt.replaceChildren(el("tr", {}, el("th", {}, "Id"), el("th", {}, "Message"), el("th", {}, "Real intent"), el("th", {}, "Model said"), el("th", { class: "num" }, "How sure")));
  for (const q of wrong) wt.append(el("tr", {}, el("td", {}, q.id), el("td", {}, q.text), el("td", {}, q.label), el("td", {}, q.pred || "(failed)"), el("td", { class: "num" }, q.confidence == null ? "n/a" : q.confidence.toFixed(2))));
  if (!wrong.length) wt.append(el("tr", {}, el("td", { colspan: 5, class: "empty" }, "No mistakes.")));
  // calibration
  const cal = $("calib"); cal.replaceChildren();
  if (r.preds.every(q => q.confidence == null)) { cal.append(el("p", { class: "empty" }, "This run has no confidence numbers (the blind agent gives none).")); return; }
  const ct = el("table", {}, el("tr", {}, el("th", {}, "Model says it is this sure"), el("th", { class: "num" }, "Messages"), el("th", { class: "num" }, "Share of all"), el("th", { class: "num" }, "How often it's right"), el("th", {}, "")));
  for (const [a, b, name] of BUCKETS) {
    const sel = r.preds.filter(q => (q.confidence || 0) >= a && (q.confidence || 0) < b);
    const acc = sel.length ? sel.filter(q => q.pred === q.label).length / sel.length : null;
    ct.append(el("tr", {}, el("td", {}, name), el("td", { class: "num" }, String(sel.length)), el("td", { class: "num" }, pct(sel.length / r.preds.length, 0)),
      el("td", { class: "num" }, acc == null ? "—" : pct(acc, 0)),
      el("td", { style: "width:40%" }, acc == null ? "" : el("span", { class: "bar", style: "width:" + Math.max(2, acc * 100) + "%" }))));
  }
  cal.append(ct);
}
(function picker() {
  const p = $("pick");
  for (const r of [...D.runs].reverse()) p.append(el("option", { value: r.id }, r.id + " · " + r.version + " · " + r.split + " · " + pct(r.accuracy) + (r.id === D.latest ? " (latest)" : "") + (r.id === D.best_train ? " (best train)" : "")));
  p.addEventListener("change", () => renderRun(p.value));
  if (D.latest) renderRun(D.latest); else $("detailsRun").style.display = "none";
})();

// ---------- cascade
(function cascade() {
  const box = $("cascade");
  if (!D.cascades.length) { box.append(el("p", { class: "empty", style: "margin-top:12px" }, "Not run yet. This fills in once cascade.py has run.")); return; }
  for (const c of D.cascades) {
    box.append(el("h3", {}, "On the " + c.split + " set" + (c.chosen_T != null ? " · chosen threshold " + c.chosen_T : "")));
    const pts = c.points.map(p => ({ ...p, kind: "T" }));
    if (c.jev_only) pts.push({ ...c.jev_only, kind: "jev" });
    if (c.agent_only) pts.push({ ...c.agent_only, kind: "agent" });
    const W = 820, H = 300, m = { l: 56, r: 30, t: 18, b: 44 };
    const xs = pts.map(p => p.cost_per_1000), ys = pts.map(p => p.accuracy * 100);
    const x0 = 0, x1 = Math.max(...xs, D.value_limit) * 1.08;
    let y0 = Math.floor((Math.min(...ys) - 2) / 5) * 5, y1 = Math.min(100, Math.ceil((Math.max(...ys) + 2) / 5) * 5);
    const X = v => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), Y = v => m.t + (y1 - v) / (y1 - y0) * (H - m.t - m.b);
    const NS = "http://www.w3.org/2000/svg";
    const s = (tag, a = {}, txt) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; return e; };
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": "Accuracy versus cost per 1,000 for each threshold" });
    for (let v = y0; v <= y1; v += 5) { svg.append(s("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) })); svg.append(s("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, v + "%")); }
    const step = x1 > 0.2 ? 0.05 : 0.02;
    for (let v = 0; v <= x1; v += step) svg.append(s("text", { x: X(v), y: H - m.b + 16, "text-anchor": "middle" }, "$" + v.toFixed(2)));
    svg.append(s("line", { x1: X(D.value_limit), x2: X(D.value_limit), y1: m.t, y2: H - m.b, stroke: "var(--text-muted)", "stroke-dasharray": "4 4" }));
    svg.append(s("text", { x: X(D.value_limit) + 6, y: m.t + 12 }, "$0.08 Best value limit"));
    svg.append(s("text", { x: (m.l + W - m.r) / 2, y: H - 6, "text-anchor": "middle" }, "cost per 1,000 messages (includes an estimate for the agent part)"));
    svg.append(s("text", { x: 14, y: (m.t + H - m.b) / 2, transform: `rotate(-90 14 ${(m.t + H - m.b) / 2})`, "text-anchor": "middle" }, "how often it's right"));
    const line = c.points.slice().sort((a, b) => a.cost_per_1000 - b.cost_per_1000);
    svg.append(s("polyline", { points: line.map(p => X(p.cost_per_1000) + "," + Y(p.accuracy * 100)).join(" "), fill: "none", stroke: "var(--series-1)", "stroke-width": 2 }));
    for (const p of pts) {
      const chosen = p.kind === "T" && p.T === c.chosen_T;
      const fill = p.kind === "T" ? "var(--series-1)" : "var(--series-2)";
      svg.append(s(p.kind === "T" ? "circle" : "rect", p.kind === "T"
        ? { cx: X(p.cost_per_1000), cy: Y(p.accuracy * 100), r: chosen ? 7 : 4.5, fill, stroke: "var(--surface-1)", "stroke-width": 2 }
        : { x: X(p.cost_per_1000) - 6, y: Y(p.accuracy * 100) - 6, width: 12, height: 12, rx: 2, fill, stroke: "var(--surface-1)", "stroke-width": 2 }));
      if (p.kind !== "T") svg.append(s("text", { x: X(p.cost_per_1000) + 10, y: Y(p.accuracy * 100) + 4, style: "font-weight:600" }, p.kind === "jev" ? "decision model only" : "agent only"));
      else if (chosen) svg.append(s("text", { x: X(p.cost_per_1000) + 10, y: Y(p.accuracy * 100) - 8, style: "font-weight:600" }, "chosen T=" + p.T));
      const hit = s("circle", { cx: X(p.cost_per_1000), cy: Y(p.accuracy * 100), r: 12, fill: "transparent" });
      hit.addEventListener("mousemove", ev => showTip(ev, [p.kind === "T" ? "threshold " + p.T : p.kind === "jev" ? "decision model only" : "agent only", "right " + pct(p.accuracy) + (p.macro_f1 != null ? " · macro-F1 " + p.macro_f1.toFixed(3) : ""), "≈ " + money(p.cost_per_1000) + " per 1,000 (est.)", p.deferred != null ? pct(p.deferred, 0) + " of messages sent to the agent" : ""]));
      hit.addEventListener("mouseleave", hideTip);
      svg.append(hit);
    }
    box.append(svg);
    box.append(el("p", { class: "how" }, "Each blue dot is one threshold: messages where the cheap model is less sure than the threshold go to the agent. Further right = more sent to the agent = more cost. Up and left of the dashed line is what we want for Best value."));
    const tt = el("table", {}, el("tr", {}, el("th", { class: "num" }, "Threshold"), el("th", { class: "num" }, "Sent to agent"), el("th", { class: "num" }, "Right"), el("th", { class: "num" }, "Macro-F1"), el("th", { class: "num" }, "Cost per 1,000 (≈ est.)")));
    for (const p of c.points) tt.append(el("tr", { class: p.T === c.chosen_T ? "best" : "" }, el("td", { class: "num" }, String(p.T)), el("td", { class: "num" }, pct(p.deferred, 0)), el("td", { class: "num" }, pct(p.accuracy)), el("td", { class: "num" }, p.macro_f1.toFixed(3)), el("td", { class: "num" }, money(p.cost_per_1000))));
    box.append(el("div", { class: "scroll", style: "margin-top:10px" }, tt));
  }
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    print("wrote", build())
