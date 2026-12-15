import * as tf from "@tensorflow/tfjs";
import Papa from "papaparse";
import readXlsx from "read-excel-file";
export function percentile(xs, f) {
  const a = xs.slice().sort((a, b) => a - b),
    p = f * (a.length - 1),
    i = Math.floor(p);
  return a[i] + (p - i) * (a[Math.ceil(p)] - a[i]);
}
async function read(file) {
  if (!file || file.size > 12000000)
    throw Error("Select a CSV or XLSX file up to 12 MB.");
  if (file.name.toLowerCase().endsWith(".xlsx")) {
    const sheets = await readXlsx(file, { getSheets: true });
    const targets = sheets.some((s) => s.name === "Home Improvement")
      ? ["Home Improvement", "Other"]
      : [sheets[0].name];
    const all = [];
    for (const sheet of targets) {
      const [keys, ...rows] = await readXlsx(file, { sheet });
      all.push(
        ...rows.map((row) =>
          Object.fromEntries(
            keys.map((k, i) => [String(k).trim().toLowerCase(), row[i]]),
          ),
        ),
      );
    }
    return all;
  }
  return Papa.parse(await file.text(), {
    header: true,
    skipEmptyLines: true,
    transformHeader: (x) => x.toLowerCase().trim(),
  }).data;
}
export async function train(file, code, sign, progress) {
  const raw = await read(file);
  const rules = Object.entries(await (await fetch("./rules.json")).json()).map(
    ([k, v]) => [k, new RegExp(v, "i")],
  );
  const data = [];
  for (const r of raw) {
    const d = new Date(r.date || r["order date"]),
      merchant = String(
        r.merchant || r.description || r["product name"] || "",
      ).trim(),
      amount =
        sign *
        Number(String(r.amount || r["total amount"]).replace(/[$,£€₹]/g, ""));
    if (
      !merchant ||
      !isFinite(amount) ||
      amount <= 0 ||
      isNaN(+d) ||
      d.getUTCFullYear() < 1900 ||
      d.getUTCFullYear() > 2100 ||
      ("currency" in r && String(r.currency).trim().toUpperCase() !== code)
    )
      continue;
    const category = String(
      r.category || rules.find(([, re]) => re.test(merchant))?.[0] || "Other",
    );
    data.push({
      date: d.toISOString().slice(0, 10),
      merchant,
      amount,
      category,
    });
  }
  if (data.length < 40 || data.length > 50000)
    throw Error(
      "Use 40–50,000 valid purchases. Check the date, currency, amount sign and column names.",
    );
  data.sort((a, b) => a.date.localeCompare(b.date));
  const n = Math.floor(0.8 * data.length),
    history = data.slice(0, n),
    freq = new Map(),
    cats = new Map();
  for (const r of history) {
    freq.set(r.merchant, (freq.get(r.merchant) || 0) + 1);
    if (!cats.has(r.category)) cats.set(r.category, []);
    cats.get(r.category).push(r.amount);
  }
  const median = percentile(
    history.map((r) => r.amount),
    0.5,
  );
  for (const [key, values] of cats) cats.set(key, percentile(values, 0.5));
  const features = data.map((r, i) => {
    const angle = (((new Date(r.date).getUTCDay() + 6) % 7) * Math.PI * 2) / 7;
    r.category_median = cats.get(r.category) || median;
    r.relative_cost = r.amount / r.category_median;
    r.period = i < n ? "Training" : "Recent";
    return [
      Math.log1p(r.amount),
      Math.log(r.relative_cost),
      Math.sin(angle),
      Math.cos(angle),
      Math.log1p(freq.get(r.merchant) || 0),
    ];
  });
  for (let j = 0; j < 5; j++) {
    const col = features.slice(0, n).map((row) => row[j]),
      center = percentile(col, 0.5),
      scale = percentile(col, 0.75) - percentile(col, 0.25) || 1;
    for (const row of features) row[j] = (row[j] - center) / scale;
  }
  await tf.setBackend("cpu");
  const model = tf.sequential();
  [12, 2, 12, 5].forEach((units, i) =>
    model.add(
      tf.layers.dense({
        units,
        ...(i === 0 ? { inputShape: [5] } : {}),
        activation: i % 2 ? "linear" : "relu",
        kernelInitializer: tf.initializers.glorotUniform({ seed: 42 + i }),
      }),
    ),
  );
  const optimizer = tf.train.adam(0.015);
  const x = tf.tensor2d(features),
    batch = tf.tensor2d(
      Array.from(
        { length: Math.min(n, 1024) },
        (_, i) => features[Math.floor((i * n) / Math.min(n, 1024))],
      ),
    );
  try {
    for (let i = 0; i < 180; i++) {
      optimizer.minimize(
        () => tf.losses.huberLoss(batch, model.apply(batch)),
        false,
      );
      if (i % 10 === 0) {
        progress(
          "Training on this device · " + Math.round((100 * i) / 180) + "%",
        );
        await tf.nextFrame();
      }
    }
    const errors = tf.tidy(() =>
      model.predict(x).sub(x).square().mean(1).dataSync(),
    );
    data.forEach((r, i) => {
      r.error = errors[i];
    });
    return { data, skipped: raw.length - data.length };
  } finally {
    x.dispose();
    batch.dispose();
    model.dispose();
    optimizer.dispose();
  }
}
