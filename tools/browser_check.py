"""Optional QA. Requires Playwright and a local Chromium. No network resources."""

import hashlib
import json
import shutil
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright


class Silent(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check():
    rows = json.loads(Path("evidence/alk/scores.json").read_text())["rows"]
    with TemporaryDirectory() as d, sync_playwright() as p:
        shutil.copy("review.html", d)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Silent(*a, directory=d))
        Thread(target=srv.serve_forever, daemon=True).start()
        b = p.chromium.launch(executable_path=shutil.which("chromium"), headless=True)
        page = b.new_page(viewport=dict(width=1600, height=804))
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "response", lambda r: errors.append(r.status) if r.status >= 400 else None
        )
        page.goto("http://127.0.0.1:%s/review.html" % srv.server_port)
        print("Chromium", b.version)
        downloads = 0
        for r in rows:
            page.select_option("#seed", str(r["seed"]))
            page.select_option("#level", r["level"])
            page.select_option("#agent", r["agent"])
            assert page.locator("#status").inner_text().lower() == r["status"]
            assert page.locator(".ops").count() == r["steps"]
            assert page.locator("#download").is_visible() == r["passed"]
            if r["passed"]:
                with page.expect_download() as dl:
                    page.click("#download")
                assert (
                    hashlib.sha256(dl.value.path().read_bytes()).hexdigest()
                    == r["artifact"]
                )
                downloads += 1
            if r["case"] == "hard-42-good":
                page.screenshot(path="evidence/trace.png")
                page.click("#inspect")
                assert (
                    json.loads(page.locator("#json").inner_text())["equals"]["score"]
                    == 1
                )
                page.click("#close")
                page.locator(".ops").nth(1).click()
                assert "withdrew" in page.locator("#now").inner_text()
                page.click("#prev")
                page.click("#next")
                page.click("#play")
                page.wait_for_function("document.getElementById('scrub').value==='3'")
                page.click("#play")
                page.click("#end")
                page.click("#benchTab")
                assert page.locator("#scores tr").count() == 10
                page.screenshot(path="evidence/evals.png")
                page.locator("#scores button").nth(6).click()
                assert page.locator("#agent").input_value() == "before"
        print(len(rows), "cases ·", downloads, "download hashes matched · controls OK")
        for width, height in [(1440, 900), (1024, 768), (390, 844), (360, 800)]:
            page.set_viewport_size({"width": width, "height": height})
            for tab in ["benchTab", "replayTab"]:
                page.click("#" + tab)
                assert page.evaluate("document.documentElement.scrollWidth") <= width
            print(width, height, "no page overflow")
        assert not errors, errors
        print("No script or HTTP errors.")
        b.close()
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    check()
