"""Browser-level regression check for a running local server. See CI."""

import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

url = "http://127.0.0.1:8503/"
for attempt in range(90):
    try:
        urlopen(url, timeout=2).close()
        break
    except OSError:
        time.sleep(1)
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 1400, "height": 1050})
    page.set_default_timeout(90000)
    page.goto(url)
    page.locator(".js-plotly-plot").nth(2).wait_for()
    page.screenshot(path="preview.png")
    page.get_by_text("Explore 15,826", exact=False).click()
    page.get_by_text("UCI Online Retail", exact=False).wait_for()
    page.get_by_text("5 historical predictions", exact=False).wait_for()
    page.get_by_text("Download review as JSON").wait_for()
    browser.close()
