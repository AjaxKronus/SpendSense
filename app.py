import os
from pathlib import Path
import streamlit as st
import plotly.express as px
from engine import backtest, sample, read_analyzer, read_file, prepare, score, forecast

st.set_page_config(page_title="SpendSense", layout="wide")
st.caption("SPENDSENSE    /    PURCHASE REVIEW")
st.title("Where did your money go?")
with st.sidebar:
    st.header("Statement")
    upload = st.file_uploader("Transactions CSV or Amazon export", type=["csv", "xlsx"])
    db = os.getenv("SPEND_ANALYZER_DB")
    analyzer = (
        not upload and db and st.checkbox("Read configured Spend Analyzer database")
    )
    retail = (
        not upload and not analyzer and st.checkbox("Explore 15,826 UK retail baskets")
    )
    currency = (
        st.selectbox("Statement currency", ["USD", "GBP", "EUR", "INR", "CAD", "AUD"])
        if upload
        else ("GBP" if retail else "USD")
    )
    symbol = {
        "USD": "$",
        "GBP": "£",
        "EUR": "€",
        "INR": "₹",
        "CAD": "CA$",
        "AUD": "A$",
    }[currency]
    negative = bool(upload) and st.checkbox("Expenses have negative signs")
    pct = st.slider("Flag errors above percentile", 90, 99, 98)
    st.caption(
        "CSV columns · date, merchant, amount, optional category. Select one currency."
    )
try:
    raw = (
        read_analyzer(Path(db))
        if analyzer
        else read_file(upload)
        if upload
        else read_file(Path("examples/retail.csv"))
        if retail
        else sample()
    )
    for column in raw.columns:
        if column.strip().lower() == "currency":
            skipped = int(
                (raw[column].astype(str).str.strip().str.upper() != currency).sum()
            )
            if skipped:
                st.warning(
                    f"Excluded {skipped} rows with non-{currency} or missing currency. No conversion applied."
                )
    df = prepare(raw, negative, currency)
except Exception as exc:
    st.error(f"Could not read statement. {exc}")
    st.stop()
if analyzer:
    st.info(
        "Spend Analyzer • Included bank and card debits only. Check for unmarked transfers and duplicates."
    )
if retail:
    st.info(
        "UCI Online Retail · UK invoices, January–November 2011 · Grouped by basket size. These are store sales in GBP."
    )
if not upload and not retail and not analyzer:
    st.info(
        "Exploring 24 months of synthetic purchases. Upload your statement in the sidebar."
    )
st.caption(
    f"{len(df)} purchases • {len(raw) - len(df)} rows excluded • {df.date.min():%b %Y} – {df.date.max():%b %Y}"
)
with st.spinner("Learning spending patterns…"):
    result = score(df, pct)
months, estimate = forecast(df)
a, b, c = st.columns(3)
a.metric("Total purchases", f"{symbol}{df.amount.sum():,.2f}")
b.metric("Unusual purchases", int(result.flagged.sum()))
c.metric(
    f"Estimate for {months.index[-1] + months.index.freq:%B %Y}",
    f"{symbol}{estimate:,.0f}" if estimate is not None else "Need 6 months",
)
left, right = st.columns([3, 2])
left.plotly_chart(
    px.line(
        x=months.index,
        y=months.values,
        markers=True,
        title="Monthly purchases",
        labels={"x": "Month", "y": currency},
    )
)
right.plotly_chart(
    px.pie(df, names="category", values="amount", hole=0.6, title="Category mix")
)
history = backtest(months)
if len(history):
    err = (history.ridge - history.actual).abs().mean()
    naive = (history.baseline - history.actual).abs().mean()
    with st.expander(f"Forecast check · {len(history)} historical predictions"):
        st.write(
            f"Mean absolute error · Ridge {symbol}{err:,.2f} · Three-month average {symbol}{naive:,.2f}"
        )
        st.caption("Each prediction uses only earlier months. Lower error is better.")
        st.dataframe(history, hide_index=True)
st.subheader("Review unusual purchases")
st.caption(
    "Relative cost compares the purchase with its category median in the training period. A value of 2 means twice the usual cost."
)
st.caption(
    "A high reconstruction error indicates an unfamiliar pattern. Review each flag manually. Forecast assumes complete months, with gaps counted as zero."
)
cats = st.multiselect("Filter categories", sorted(result.category.unique()))
view = result[result.category.isin(cats)] if cats else result
st.plotly_chart(
    px.scatter(
        view,
        x="date",
        y="amount",
        color="flagged",
        hover_data=["merchant", "category", "error"],
        color_discrete_map={True: "#e35437", False: "#1e9489"},
    )
)
if st.checkbox("Only show flagged purchases", True):
    view = view[view.flagged]
st.dataframe(view.sort_values("error", ascending=False), hide_index=True)
st.download_button(
    "Download review as JSON",
    view.to_json(orient="records", date_format="iso"),
    "review.json",
)
