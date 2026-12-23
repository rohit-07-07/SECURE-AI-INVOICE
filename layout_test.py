from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from level3_browser import local_app

with local_app() as base, sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport=dict(width=360, height=800))
    page.goto(base)
    page.click(".theme")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    user, password = Path(".env.demo").read_text().splitlines()[0].split()[:2]
    page.fill("[name=name]", user)
    page.fill("[name=password]", password)
    page.click(".login button")
    page.wait_for_selector(".upload")
    page.get_by_text("Live updates", exact=True).wait_for()
    for width in (360, 768, 1440):
        page.set_viewport_size(dict(width=width, height=950))
        for _ in range(2):
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if width == 360:
                page.screenshot(
                    path="mobile-"
                    + page.locator("html").get_attribute("data-theme")
                    + ".png"
                )
            page.click(".theme")
    print("Layout checks passed")
    page.goto("about:blank")
    browser.close()
