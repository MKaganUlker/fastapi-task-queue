"""Saves the dashboard as a picture: python monitoring/screenshot.py dashboard.png"""

import sys

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=2)
    page.goto("http://127.0.0.1:3000/d/jobs?kiosk&theme=light&from=now-5m&to=now")
    page.get_by_text("Jobs per minute").wait_for(timeout=60_000)
    page.wait_for_timeout(6_000)
    page.screenshot(path=sys.argv[1])
    browser.close()
