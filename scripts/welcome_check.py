"""Optional walkthrough with a real trial engine, scripted model and isolated data."""

import argparse
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / "tests"))
from test_welcome import Model, guess

from integrations import news, welcome
from mimico.api import create


def check(out):
    model = Model()
    model.steps = [
        guess("alan"),
        {"role": "assistant", "content": "One more try?"},
        guess("anna"),
        {"role": "assistant", "content": "Hello Anna!"},
    ]
    with (
        tempfile.TemporaryDirectory() as home,
        socket.socket() as sock,
        sync_playwright() as p,
    ):
        sock.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        app = create(home, model, extensions=[welcome.register, news.register])
        host = app.state.engine
        host.model = None
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        t = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        t.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.1)
            b = p.chromium.launch(
                executable_path=shutil.which("chromium"), args=["--no-sandbox"]
            )
            pg = b.new_page(locale="zh-CN", viewport={"width": 1300, "height": 820})
            pg.set_default_timeout(30000)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))

            def step(name):
                pg.wait_for_selector('body[data-step="' + name + '"]')

            def button(key):
                pg.click('[data-act="' + key + '"]')

            def snap(key):
                assert pg.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth+1"
                ), key
                if out:
                    pg.screenshot(path=out / (key + ".png"), full_page=True)

            pg.goto(base)
            pg.wait_for_url("**/welcome.html")
            step("intro")
            assert not pg.is_visible('[data-act="name"]')
            snap("config")
            host.model = model
            button("check")
            pg.wait_for_selector('[data-act="name"]')
            snap("intro")
            assert pg.locator("html").get_attribute("lang") == "en"
            pg.set_viewport_size({"width": 350, "height": 750})
            for loc in ("ja", "es", "fr", "zh", "en"):
                pg.select_option("#lang", loc)
                snap("intro-" + loc)
            button("name")
            pg.fill("#nickname", "test123")
            pg.click("#name button")
            assert pg.inner_text("#error")
            pg.fill("#nickname", "Anna")
            pg.click("#name button")
            step("grant")
            snap("grant")
            assert not model.inputs
            assert "Anna" not in pg.input_value("#goal")
            pg.click("#grant button")
            step("board")
            pg.wait_for_selector('[data-act="continue"]')
            assert "A → 4" in pg.inner_text("table").replace("\u00a0", " ")
            snap("wait")
            pg.reload()
            button("continue")
            pg.wait_for_selector('[data-act="share"]')
            snap("won")
            assert "Anna" in pg.inner_text("h1")
            assert not host.s.all("SELECT id FROM events WHERE kind='feedback'")
            button("share")
            pg.click("#send button")
            pg.wait_for_selector('.mine:has-text("Anna")')
            pg.click('[data-cmd="menu"]')
            pg.click('dialog a[href="/welcome.html"]')
            step("board")
            button("finish")
            pg.route(
                "**/api/news/preview",
                lambda route: route.fulfill(
                    json={
                        "date": "2026-06-01",
                        "timezone": "UTC",
                        "errors": {},
                        "items": [
                            {
                                "title": "First read <b>only</b>",
                                "source": "Reporter",
                                "published_at": "2026-06-01T13:10:00+00:00",
                                "url": "https://example.com/story",
                            }
                        ],
                    }
                ),
            )
            button("preview")
            pg.wait_for_selector(".headlines a")
            assert "<b>only</b>" in pg.inner_text(".headlines a")
            assert pg.locator(".headlines a b").count() == 0
            snap("headlines")
            button("news")
            assert "news" in pg.input_value("#text")
            pg.click("#skip")
            pg.wait_for_selector("#talk-open")
            assert not errors, errors
            b.close()
            print(
                "Welcome, five locales, private trial, continuation, opt-in name and news draft OK"
            )
        finally:
            server.should_exit = True
            t.join(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    path = parser.parse_args().screenshots
    if path:
        path.mkdir(parents=True, exist_ok=True)
    check(path)
