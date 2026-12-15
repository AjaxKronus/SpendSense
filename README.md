# SpendSense

## [Launch SpendSense in your browser ↗](https://ajaxkronus.github.io/SpendSense/)

Open **UK retail** for the public dataset, or choose **Use my statement** to train on your own CSV or XLSX. No installation or sign-in is required. Files stay on your device.

How unusual is this purchase compared with similar ones, and how reliable is the next month's forecast? Train a PyTorch autoencoder on your own statement, review flagged transactions and compare two forecasting methods.

![Household spending dashboard with the monthly trend, category mix and an expense spike](docs/preview.png)

**Two ways to test it**  
Start with a simulated household and find the $1,100 cafe bill. Then select **Explore 15,826 UK retail baskets** to run the same pipeline on real invoice totals. The dashboard compares ridge regression against a trailing average using only earlier months for each prediction.

[![Clean installation and tests](https://github.com/AjaxKronus/SpendSense/actions/workflows/check.yml/badge.svg)](https://github.com/AjaxKronus/SpendSense/actions/workflows/check.yml)

**What the historical check found.** On the retail sample, the trailing three-month average had lower mean absolute error (£214,049) than ridge regression (£240,207) across five one-month forecasts. The headline still shows the ridge estimate. Open Forecast check to compare both methods before relying on it. These are aggregate store totals, and five comparisons are too few to select a universal winner.

[View the clean Linux installation and browser test](https://github.com/AjaxKronus/SpendSense/actions/runs/49666433320) that produced this screenshot.

## Browser edition

The two example datasets use precomputed scores from the PyTorch engine. For personal files the site trains a TensorFlow.js autoencoder locally with the same layer sizes and feature definitions. To limit browser workload it samples at most 1,024 training rows from the oldest 80% and scores all rows. Scores can differ from Python. Upload 40–50,000 valid purchases in a file up to 12 MB. The review table shows the first 200 matches and the JSON export includes all filtered rows. The SQLite integration requires the local Python app.

To rebuild, run `python export_web.py` with the Python dependencies installed, then enter web/ and run `npm ci` and `npm run build`. Publish the contents of web/dist/ to gh-pages.

[Live browser tests](https://github.com/AjaxKronus/SpendSense/actions/workflows/live.yml) run against the public URL.

## Run on your machine

Use **Python 3.12**. A CPU is sufficient. The first setup requires internet. Windows users can double-click Start.cmd after cloning, or use the terminal instructions below.

```bash
git clone https://github.com/AjaxKronus/SpendSense.git
cd SpendSense
python -m venv .venv
# macOS/Linux (use python3.12 above if necessary)
source .venv/bin/activate
# Windows PowerShell users should instead run .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address=127.0.0.1 --server.port=8503 --browser.gatherUsageStats=false
```

Open [localhost:8503](http://127.0.0.1:8503) and stop the server with Ctrl+C. Run commands from the repository root. The service is intended for local use. It has no login or public internet protections.

Run `python -m unittest -v` to check the core functionality. The [workflow](.github/workflows/check.yml) also installs from scratch and tests the interface in Chromium. No private datasets or API keys are required.

## First review

1. Leave the sidebar at its defaults to explore two years of simulated purchases. Open the flagged table and look for the unusually expensive River Cafe purchase.
2. Move the percentile slider higher to flag fewer transactions. The training history stays fixed. The slider changes the cutoff.
3. Choose a category to narrow the scatter plot and review table. Headline totals, the forecast and category chart still refer to the entire import.
4. Download the filtered review as JSON. It may contain merchant names and dates. Store it privately.

## Data sources

The demo loads first. Select one of the following inputs in the sidebar.

- **CSV** accepts UTF-8 data with ISO dates and amounts in one currency. Use positive purchases by default. Select the negative-sign option for debit-negative statements. A description column can replace merchant. An existing category takes precedence over the built-in rules.
- **Spend Analyzer** reads a compatible SQLite database in read-only mode. Set the environment variable `SPEND_ANALYZER_DB` to the file path before starting the app. The checkbox appears when the path exists. The query uses negative bank and credit card entries in `raw_transactions` where `excluded_from_totals = 0`. It skips receipt sources, flips debit signs and falls back to raw_description for missing merchants. Unmarked settlements, transfers or duplicates can still inflate totals.
- **Amazon** accepts a matching XLSX upload. Only Home Improvement and Other are combined. Order Date, Product Name and Total Amount become date, merchant and amount. Saved carts are excluded. Verify that amounts represent distinct line items before using the totals.

```csv
date,merchant,amount,category
2025-02-01,Oak Market,47.29,Groceries
2025-02-03,River Cafe,12.50,
```

Supply at least 40 valid purchases. Invalid dates, missing merchants, zero amounts and opposite-sign rows are excluded. Credits and refunds are not netted. When a currency column exists, only rows in the selected currency are included. Choose the matching currency in the sidebar. No FX conversion is performed. Use one currency and avoid combining pending and settled copies.

## How it learns

- **Categories** use the editable merchant patterns in engine.py. The first matching rule wins, with Other as the fallback.
- **Anomalies** use the earliest 80% of purchases to fit a robust scaler and a 5 → 12 → 2 → 12 → 5 network. Adam minimizes smooth L1 reconstruction loss over 180 passes. The per-row error is mean squared reconstruction error. A score above the chosen training percentile triggers review. The table distinguishes training rows from recent rows.
- **Forecast** uses ridge regression over consecutive three-month windows to predict the month following the latest transaction. At least six calendar months are needed. Missing months count as zero and partial months can depress the estimate.
- **Privacy** requires no external model service. Streamlit retrains in memory on each interaction. The app does not write back to the source. Keep the server bound to localhost.

## Validation and limits

The unit tests check sign handling, the injected outlier, category assignment and the minimum forecasting window. For real evaluation, manually label a later period, measure precision among flagged rows and compare rolling forecast errors against a three-month average. A flag indicates an unusual pattern and does not establish fraud. The estimate is exploratory.

## Project files

| File | Responsibility |
|---|---|
| app.py | Streamlit controls, charts and export |
| engine.py | Input adapters, feature preparation, PyTorch training and forecast |
| test_engine.py | Repeatable checks on synthetic data |



## Data provenance

[Chen, D. (2015). Online Retail. UCI Machine Learning Repository](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The included subset aggregates positive UK sales lines by invoice from January through November 2011. Customer and invoice IDs are removed. Basket-size bands are derived from units. This represents store turnover, not individual spending. To rebuild, download the [original ZIP](https://archive.ics.uci.edu/dataset/352/online-retail) and run `python retail.py path/to/online+retail.zip`.

## Related PyTorch projects

[GeoVision](https://github.com/AjaxKronus/GeoVision) · [TalentStream-AI](https://github.com/AjaxKronus/TalentStream-AI)
