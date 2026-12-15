"""Test the public URL with a fresh browser and nonpersonal inputs."""

import json
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page = browser.new_page()
    page.set_default_timeout(90000)
    page.on("pageerror", lambda err: print("JS error", err))
    page.on("response", lambda r: print(r.status, r.url) if r.status >= 400 else None)
    page.goto("https://ajaxkronus.github.io/SpendSense/")
    page.get_by_text("Use my statement").click()
    from datetime import date, timedelta

    csv = (
        "date,merchant,amount"
        + chr(10)
        + chr(10).join(
            f"{date(2025, 1, 1) + timedelta(days=i * 3)},Test cafe,{999 if i == 89 else 12 + i % 5}"
            for i in range(90)
        )
    )
    page.locator("input[type=file]").set_input_files(
        {"name": "sample.csv", "mimeType": "text/csv", "buffer": csv.encode()}
    )
    page.get_by_text("Train and analyze").click()
    page.wait_for_function("() => !document.querySelector('#train').disabled")
    print(page.locator("#status").inner_text())
    assert "90 purchases" in page.locator("#status").inner_text()
    assert "999.00" in page.locator("tbody").inner_text()
    with page.expect_download() as d:
        page.get_by_text("Export review JSON").click()
    assert json.loads(d.value.path().read_text())[0]["amount"] == 999
    browser.close()
