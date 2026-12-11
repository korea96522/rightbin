"""Local screenshot pass: run the app in-process, drive Chromium, save PNGs.

Usage:  python3 scripts/shots.py [out_dir]
Requires playwright + a Chromium build (see docs/DEMO.md).
"""

from __future__ import annotations

import os
import pathlib
import sys
import threading
import time
from wsgiref.simple_server import make_server

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rightbin.app import create_app  # noqa: E402

HOST, PORT = "127.0.0.1", 5077


def serve() -> None:
    app = create_app(db_path=ROOT / "var" / "shots.db")
    httpd = make_server(HOST, PORT, app)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


def main() -> None:
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "screenshots")
    out.mkdir(parents=True, exist_ok=True)
    db = ROOT / "var" / "shots.db"
    if db.exists():
        db.unlink()
    httpd = serve()
    time.sleep(0.6)
    base = f"http://{HOST}:{PORT}"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 940}, device_scale_factor=1)
        page.goto(base, wait_until="networkidle")
        page.wait_for_timeout(600)
        page.screenshot(path=str(out / "01-home.png"))

        page.fill("#q", "ㅍㅌㅂ")
        page.wait_for_timeout(500)
        page.screenshot(path=str(out / "02-search-initials.png"))

        # A week of synthetic history so the impact view has something to show.
        sys.path.insert(0, str(ROOT / "scripts"))
        from seed_demo import seed  # noqa: E402

        seed(db, days=7, per_day=4)
        page.goto(base, wait_until="networkidle")
        page.wait_for_timeout(300)

        page.goto(f"{base}/#/item/pet-water", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(out / "03-verdict-clean.png"))

        page.goto(f"{base}/#/item/pet-water?q_soiled=heavy", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "04-verdict-dirty.png"))

        page.goto(f"{base}/#/item/box-styro?q_soiled=clean", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "05-styrofoam.png"))

        page.goto(f"{base}/#/item/sofa?q_size=large", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "06-bulky.png"))

        for item in ("pet-water", "box-styro", "battery-aa", "glass-jar", "paper-milk", "sofa"):
            page.goto(f"{base}/#/item/{item}", wait_until="networkidle")
            page.click("#log-btn")
            page.wait_for_timeout(250)

        page.goto(f"{base}/#/impact", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(out / "07-impact.png"))

        page.goto(f"{base}/#/method", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "08-method.png"))

        page.goto(base, wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "09-home-with-history.png"))

        mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        mobile.goto(f"{base}/#/item/paper-milk", wait_until="networkidle")
        mobile.wait_for_timeout(500)
        mobile.screenshot(path=str(out / "10-mobile-verdict.png"), full_page=False)

        browser.close()

    httpd.shutdown()
    print("saved to", out)


if __name__ == "__main__":
    main()
