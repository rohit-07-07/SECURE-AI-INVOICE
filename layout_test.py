from browser_test import make_server, application, threading, sync_playwright, Path
from playwright.sync_api import expect

with make_server("127.0.0.1", 8078, application) as server, sync_playwright() as p:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport=dict(width=360, height=800))
    page.goto("http://localhost:8078")
    page.click(".theme")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    user, password = Path(".env.demo").read_text().splitlines()[0].split()[:2]
    page.fill("[name=name]", user)
    page.fill("[name=password]", password)
    page.click(".login button")
    page.wait_for_selector(".upload")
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
    browser.close()
    server.shutdown()
