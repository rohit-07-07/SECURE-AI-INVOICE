"""Offline integration of ASGI, SMTP, role-specific panels and signed previews."""

import os, threading, time, smtplib
from pathlib import Path
import uvicorn, pyotp
from playwright.sync_api import sync_playwright, expect
from core.asgi import application
from ledger.mail_fixture import port, signed_mail
from ledger.inbound import address
from ledger.management.commands.inbound import Handler
from aiosmtpd.controller import Controller


from contextlib import contextmanager


@contextmanager
def local_app():
    number = port()
    server = uvicorn.Server(
        uvicorn.Config(
            application,
            host="127.0.0.1",
            port=number,
            lifespan="off",
            ws="websockets-sansio",
            access_log=False,
            log_level="error",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        yield f"http://localhost:{number}/"
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def exercise():
    credentials = {
        line[0]: line[1:]
        for line in map(
            str.split, Path(os.environ["DEMO_FILE"]).read_text().splitlines()
        )
    }
    destination = address("Kaveri")
    sender = "supplier@supplier.invalid"
    raw, records = signed_mail(
        destination, Path("examples/steel.pdf").read_bytes(), sender
    )
    listener = Controller(Handler(records), hostname="127.0.0.1", port=port())
    listener.start()
    try:
        with local_app() as base, sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)

            def login(name):
                page = browser.new_page()
                page.set_default_timeout(12000)
                page.goto(base)
                page.fill("[name=name]", name)
                page.fill("[name=password]", credentials[name][0])
                if len(credentials[name]) > 1:
                    page.fill("[name=otp]", pyotp.TOTP(credentials[name][1]).now())
                page.click(".login button")
                page.get_by_text("Live updates", exact=True).wait_for()
                return page

            supplier = login("supplier")
            second = login("second")
            outside = login("outside")
            admin = login("admin")
            admin.locator("details.mail summary").click()
            with smtplib.SMTP(
                "127.0.0.1", listener.port, local_hostname="localhost"
            ) as mail:
                mail.sendmail(sender, destination, raw)
                mail.sendmail(
                    sender, destination, raw.replace(b"Synthetic invoice", b"Forgery")
                )
            expect(supplier.locator(".row")).to_have_count(1, timeout=9000)
            expect(second.locator(".row")).to_have_count(0)
            expect(outside.locator(".row")).to_have_count(0)
            admin.locator("details.mail").get_by_text("Flagged", exact=False).wait_for()
            admin.locator("details.mail").get_by_text(
                "Accepted", exact=False
            ).wait_for()
            supplier.locator(".row").click()
            supplier.wait_for_selector("img")
            assert supplier.locator("img").first.evaluate(
                "async i=>{await i.decode();return i.naturalWidth}"
            )
            supplier.get_by_text("Request simulated destination change").click()
            admin.get_by_text("Payments blocked", exact=False).wait_for()
            admin.get_by_text("Verify integrity", exact=True).click()
            admin.get_by_text("Ledger verified · 1 entries", exact=True).wait_for()
            for page in [admin, supplier, second, outside]:
                page.goto("about:blank")
            browser.close()
        print("Level 3 browser flow passed")
    finally:
        listener.stop()


if __name__ == "__main__":
    exercise()
