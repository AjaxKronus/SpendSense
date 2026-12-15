import Plotly from "plotly.js-basic-dist-min";
const el = (id) => document.getElementById(id);
let data = [],
  view = [],
  money,
  code,
  errors;
const sum = (a) => a.reduce((v, x) => v + x, 0);
const avg = (a) => sum(a) / a.length;
function predict(v) {
  const scale = avg(v),
    rows = v
      .slice(3)
      .map((y, i) => [...v.slice(i, i + 3).map((x) => x / scale), y]);
  const means = rows[0].map((_, j) => avg(rows.map((r) => r[j])));
  const a = [0, 1, 2].map((i) =>
    means.map(
      (m, j) =>
        Number(i === j) + sum(rows.map((r) => (r[i] - means[i]) * (r[j] - m))),
    ),
  );
  for (let i = 0; i < 3; i++) {
    const p = a[i][i];
    a[i] = a[i].map((x) => x / p);
    for (let k = 0; k < 3; k++)
      if (k !== i) a[k] = a[k].map((x, j) => x - a[k][i] * a[i][j]);
  }
  return Math.max(
    0,
    means[3] + sum(v.slice(-3).map((x, i) => (x / scale - means[i]) * a[i][3])),
  );
}
function chart(id, traces, options = {}) {
  Plotly.react(
    el(id),
    traces,
    {
      margin: { t: 12, b: 42, l: id === "mix" ? 8 : 70, r: 16 },
      font: { family: "system-ui", color: "#34525c" },
      showlegend: false,
      colorway: [
        "#087568",
        "#e89c42",
        "#447ac7",
        "#986bc1",
        "#cd5967",
        "#486a72",
        "#55b6a8",
      ],
      ...options,
    },
    { responsive: true, displayModeBar: false },
  );
}
function display() {
  const totals = new Map(),
    cats = new Map();
  for (const r of data) {
    const m = r.date.slice(0, 7);
    totals.set(m, (totals.get(m) || 0) + r.amount);
    cats.set(r.category, (cats.get(r.category) || 0) + r.amount);
  }
  const start = new Date(data[0].date.slice(0, 7) + "-01"),
    end = new Date(data.at(-1).date);
  const x = [],
    y = [];
  while (start <= end) {
    const m = start.toISOString().slice(0, 7);
    x.push(m);
    y.push(totals.get(m) || 0);
    start.setUTCMonth(start.getUTCMonth() + 1);
  }
  money = (v) =>
    v.toLocaleString("en-US", {
      style: "currency",
      currency: code,
      maximumFractionDigits: 0,
    });
  el("total").textContent = money(sum(y));
  el("forecast").textContent = "Estimate · " + start.toISOString().slice(0, 7);
  const value = document.createElement("strong");
  value.textContent = y.length >= 6 ? money(predict(y)) : "Need 6 months";
  el("forecast").append(value);
  const tests = y
    .slice(6)
    .map((v, i) => [
      Math.abs(v - predict(y.slice(0, i + 6))),
      Math.abs(v - avg(y.slice(i + 3, i + 6))),
    ]);
  el("accuracy").textContent = tests.length
    ? "Mean absolute error over " +
      tests.length +
      " monthly forecasts · Ridge " +
      money(avg(tests.map((t) => t[0]))) +
      " · Three-month average " +
      money(avg(tests.map((t) => t[1]))) +
      ". Lower is better. Gaps count as zero and partial months affect estimates."
    : "At least seven calendar months are needed for a historical check.";
  el("dashboard").hidden = false;
  chart(
    "months",
    [
      {
        type: "scatter",
        mode: "lines+markers",
        x,
        y,
        fill: "tozeroy",
        fillcolor: "rgba(8,117,104,.08)",
      },
    ],
    { yaxis: { title: { text: code } } },
  );
  const top = [...cats].sort((a, b) => b[1] - a[1]);
  if (top.length > 8)
    top.splice(7, Infinity, ["Remaining", sum(top.slice(7).map((x) => x[1]))]);
  chart(
    "mix",
    [
      {
        type: "pie",
        hole: 0.6,
        labels: top.map(([s]) => escapeText(s)),
        values: top.map((t) => t[1]),
        textposition: "inside",
        textinfo: "percent",
      },
    ],
    { showlegend: true, legend: { orientation: "h" } },
  );
  el("filter").replaceChildren(
    new Option("All categories", ""),
    ...[...cats.keys()].map((c) => new Option(c, c)),
  );
  errors = data
    .filter((r) => r.period === "Training")
    .map((r) => r.error)
    .sort((a, b) => a - b);
  update();
}
const escapeText = (s) =>
  s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
function update() {
  const p = +el("pct").value;
  el("value").textContent = p;
  const i = (p * (errors.length - 1)) / 100,
    k = Math.floor(i),
    limit = errors[k] + (i - k) * (errors[Math.ceil(i)] - errors[k]);
  for (const row of data) row.flagged = row.error > limit;
  el("flags").textContent = data
    .filter((r) => r.flagged)
    .length.toLocaleString();
  const cat = el("filter").value,
    subset = data.filter((r) => !cat || cat === r.category);
  chart(
    "points",
    [false, true].map((flag) => {
      const a = subset.filter((r) => r.flagged === flag);
      return {
        type: "scatter",
        mode: "markers",
        name: flag ? "Flagged" : "Typical",
        x: a.map((r) => r.date),
        y: a.map((r) => r.amount),
        text: a.map((r) => escapeText(r.merchant)),
        marker: {
          color: flag ? "#cc472a" : "#087568",
          opacity: flag ? 0.95 : 0.48,
          size: flag ? 9 : 5,
        },
      };
    }),
    { showlegend: true, legend: { orientation: "h" } },
  );
  view = subset
    .filter((r) => !el("only").checked || r.flagged)
    .sort((a, b) => b.error - a.error);
  el("count").textContent =
    view.length > 200
      ? "Showing top 200 of " + view.length
      : view.length + " purchases";
  el("rows").replaceChildren(
    ...view.slice(0, 200).map((r) => {
      const tr = document.createElement("tr");
      for (const s of [
        r.date,
        r.merchant,
        r.category,
        r.amount.toFixed(2) + " " + code,
        r.relative_cost.toFixed(2) + "×",
        r.error.toFixed(4),
        r.period,
      ]) {
        tr.insertCell().textContent = s;
      }
      return tr;
    }),
  );
}
async function load(name) {
  const status = (s) => (el("status").textContent = s);
  for (const b of document.querySelectorAll("button")) b.disabled = true;
  el("dashboard").hidden = true;
  status("Loading purchases…");
  try {
    if (name === "upload") {
      const result = await (
        await import("./train.js")
      ).train(
        el("file").files[0],
        el("currency").value,
        el("negative").checked ? -1 : 1,
        status,
      );
      data = result.data;
      code = el("currency").value;
      status(
        data.length +
          " purchases · " +
          result.skipped +
          " excluded · Browser-trained model",
      );
    } else {
      data = await (await fetch("./" + name + ".json")).json();
      code = name === "retail" ? "GBP" : "USD";
      status(
        name === "retail"
          ? "UK store sales · January–November 2011 · GBP · PyTorch scores"
          : "Simulated household · 601 purchases · USD · PyTorch scores",
      );
    }
    for (const b of document.querySelectorAll("nav button"))
      b.classList.toggle("active", b.id === name);
    el("panel").hidden = name !== "upload";
    display();
  } catch (e) {
    status(e.message);
  } finally {
    for (const b of document.querySelectorAll("button")) b.disabled = false;
  }
}
el("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(view.map((r) => ({ ...r, currency: code })))], {
      type: "application/json",
    }),
  );
  a.download = "review.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
for (const key of ["household", "retail"]) el(key).onclick = () => load(key);
el("upload").onclick = () => {
  el("panel").hidden = !el("panel").hidden;
};
el("train").onclick = () => load("upload");
for (const key of ["pct", "only", "filter"]) el(key).onchange = update;
load("household");
