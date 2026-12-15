"""Local, positive-outflow transaction analysis."""

import re
import numpy as np
import pandas as pd
import torch
from torch import nn
from sklearn.linear_model import Ridge
from sklearn.preprocessing import RobustScaler

torch.set_num_threads(4)

RULES = {
    "Groceries": "market|grocery|grocers|whole foods|safeway|trader joe",
    "Dining": "cafe|coffee|pizza|restaurant|bistro|doordash",
    "Transport": "uber|lyft|transit|fuel|shell|parking",
    "Housing": "rent|mortgage",
    "Utilities": "internet|electric|water bill|power",
    "Subscriptions": "netflix|spotify|hulu|subscription",
    "Shopping": "amazon|target|costco|store",
}


def sample():
    rng = np.random.default_rng(22)
    stores = [
        "Oak Market",
        "River Cafe",
        "Transit",
        "Rent",
        "Electric",
        "Spotify",
        "Target",
    ]
    rows = []
    for month in pd.date_range("2024-01", periods=24, freq="MS"):
        for i, store in enumerate(stores):
            for j in range([5, 8, 6, 1, 1, 1, 3][i]):
                cost = [70, 14, 8, 1550, 90, 11, 53][i] * rng.uniform(0.85, 1.15)
                rows.append(
                    [
                        month + pd.Timedelta(days=int(rng.integers(0, 28))),
                        store,
                        round(cost, 2),
                    ]
                )
    rows.append([pd.Timestamp("2025-12-28"), "River Cafe", 1100.0])
    return pd.DataFrame(rows, columns=["date", "merchant", "amount"])


def read_file(file):
    if file.name.lower().endswith(".xlsx"):
        return pd.concat(
            pd.read_excel(file, sheet_name=["Home Improvement", "Other"]).values()
        )
    return pd.read_csv(file)


def prepare(raw, negative=False, currency="USD"):
    df = raw.copy()
    df.columns = df.columns.str.strip().str.lower()
    for key, alias in {
        "date": "order date",
        "merchant": "product name",
        "amount": "total amount",
    }.items():
        if key not in df and alias in df:
            df[key] = df[alias]
    if "merchant" not in df and "description" in df:
        df["merchant"] = df.description
    if not {"date", "merchant", "amount"} <= set(df):
        raise ValueError("Include date, merchant and amount columns.")
    if "currency" in df:
        df = df[df.currency.astype(str).str.strip().str.upper().eq(currency)].copy()
    df["date"] = pd.to_datetime(
        df.date, errors="coerce", format="mixed", utc=True
    ).dt.tz_localize(None)
    df["amount"] = pd.to_numeric(
        df.amount.astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce"
    )
    if negative:
        df["amount"] *= -1
    df = (
        df[df.amount.gt(0) & np.isfinite(df.amount)]
        .dropna(subset=["merchant", "date"])
        .copy()
    )
    if len(df) < 40:
        raise ValueError("Provide at least 40 valid purchases. Check the expense sign.")

    def assign(name):
        return next(
            (cat for cat, rule in RULES.items() if re.search(rule, str(name), re.I)),
            "Other",
        )

    if "category" not in df:
        df["category"] = None
    df["category"] = df.category.fillna(df.merchant.map(assign))
    return (
        df[["date", "merchant", "amount", "category"]]
        .sort_values("date")
        .reset_index(drop=True)
    )


def score(df, percentile=98):
    n = int(0.8 * len(df))
    history = df.iloc[:n]
    typical = history.groupby("category").amount.median()
    relative = df.amount / df.category.map(typical).fillna(history.amount.median())
    day = df.date.dt.dayofweek * 2 * np.pi / 7
    features = np.column_stack(
        [
            np.log1p(df.amount),
            np.log(relative),
            np.sin(day),
            np.cos(day),
            np.log1p(df.merchant.map(history.merchant.value_counts()).fillna(0)),
        ]
    )
    scaled = RobustScaler().fit(features[:n]).transform(features)
    x = torch.tensor(scaled, dtype=torch.float32)
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(42)
        model = nn.Sequential(
            nn.Linear(5, 12),
            nn.ReLU(),
            nn.Linear(12, 2),
            nn.Linear(2, 12),
            nn.ReLU(),
            nn.Linear(12, 5),
        )
        opt = torch.optim.Adam(model.parameters(), lr=0.015)
        for _ in range(180):
            loss = nn.functional.smooth_l1_loss(model(x[:n]), x[:n])
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            errors = (model(x) - x).square().mean(1).numpy()
    threshold = np.percentile(errors[:n], percentile)
    return df.assign(
        category_median=typical.reindex(df.category)
        .fillna(history.amount.median())
        .to_numpy(),
        relative_cost=relative.round(2),
        error=errors,
        flagged=errors > threshold,
        period=np.where(np.arange(len(df)) < n, "Training", "Recent"),
    )


def forecast(df):
    monthly = df.set_index("date").amount.resample("MS").sum()
    if len(monthly) < 6:
        return monthly, None
    return monthly, predict_next(monthly.values)


def predict_next(v):
    windows = np.lib.stride_tricks.sliding_window_view(v, 4)
    model = Ridge(alpha=1.0).fit(windows[:, :3] / v.mean(), windows[:, 3])
    return max(0.0, model.predict([v[-3:] / v.mean()])[0])


def read_analyzer(path):
    """Read included bank and card debits. Keep the source database unchanged."""
    import sqlite3
    from contextlib import closing

    with closing(
        sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    ) as con:
        return pd.read_sql_query(
            """
            SELECT date, COALESCE(NULLIF(merchant,''),raw_description) AS merchant,
                   -amount AS amount, NULLIF(category,'') AS category
            FROM raw_transactions
            WHERE source IN ('bank_csv','credit_card')
              AND amount < 0 AND excluded_from_totals = 0
        """,
            con,
        )


def backtest(months):
    """At each month boundary use only earlier months to predict the next."""
    values = months.to_numpy()
    rows = []
    for i in range(6, len(values)):
        if values[:i].mean() <= 0:
            continue
        rows.append(
            [
                months.index[i],
                values[i],
                predict_next(values[:i]),
                values[i - 3 : i].mean(),
            ]
        )
    return pd.DataFrame(rows, columns=["month", "actual", "ridge", "baseline"])
