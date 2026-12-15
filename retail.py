"""Rebuild the anonymized retail basket sample from Chen (2015), UCI."""

from pathlib import Path
from zipfile import ZipFile
import sys
import openpyxl
import pandas as pd

if __name__ == "__main__":
    invoices = {}
    with ZipFile(sys.argv[1]) as z, z.open("Online Retail.xlsx") as raw:
        rows = openpyxl.load_workbook(raw, read_only=True, data_only=True).active.values
        next(rows)
        for invoice, _, _, units, day, price, _, country in rows:
            if (
                country != "United Kingdom"
                or units <= 0
                or price <= 0
                or not (day.year == 2011 and day.month <= 11)
            ):
                continue
            record = invoices.setdefault(invoice, [day, 0, 0])
            record[1] += units * price
            record[2] += units
    df = pd.DataFrame(
        invoices.values(), columns=["date", "amount", "units"]
    ).sort_values("date")
    df["category"] = pd.cut(
        df.pop("units"),
        [0, 10, 50, 200, float("inf")],
        labels=["1–10 items", "11–50 items", "51–200 items", "201+ items"],
    )
    df["amount"] = df.amount.round(2)
    df["merchant"] = "Online retail"
    df["currency"] = "GBP"
    Path("examples").mkdir(exist_ok=True)
    df.to_csv("examples/retail.csv", index=False)
    print(df.shape)
