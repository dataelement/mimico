"""Optional walkthrough with a real trial engine, scripted model and isolated data."""

import argparse
import os
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / "tests"))
from test_welcome import Model, guess

from integrations import connections, search, welcome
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
        patch.dict(
            os.environ,
            MIMICO_MODEL="test-gateway",
            OPENAI_BASE_URL="https://gateway.example/v1",
            OPENAI_API_KEY="",
            MIMICO_GGUF="",
            MIMICO_SEARXNG_URL="",
        ),
        socket.socket() as sock,
        sync_playwright() as p,
    ):
        sock.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        app = create(
            home,
            extensions=[
                welcome.register,
                search.register,
                connections.register,
            ],
        )
        fields = {}

        def save(values):
            fields.clear()
            fields.update(values)

        connections.add_service(
            app,
            "sample",
            label="Sample integration",
            host="https://api.example",
            fields={"id": "Key ID", "secret": "Secret Key"},
            configure=save,
            connected=lambda: bool(fields),
        )
        host = app.state.engine
        assert host.model is None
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
            button("connect")
            pg.wait_for_selector("#connections input")
            assert pg.input_value("#connections select") == "model"
            temporary = secrets.token_urlsafe(24)
            pg.fill("#connections input", temporary)
            pg.click("#connections .apply")
            pg.wait_for_selector('[data-act="name"]')
            assert host.model.model == "test-gateway" and host.model.key == temporary
            assert temporary not in pg.content()
            assert temporary not in pg.evaluate(
                "JSON.stringify([sessionStorage,localStorage])"
            )
            host.model = model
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
            assert pg.locator(".marks span").all_text_contents() == ["✓", "×", "×", "×"]
            assert pg.locator(".tiles .hit").count() == 1
            snap("wait")
            pg.reload()
            button("continue")
            pg.wait_for_selector('[data-act="share"]')
            snap("won")
            assert "Anna" in pg.inner_text("h1")
            assert not host.s.all("SELECT id FROM events WHERE kind='feedback'")
            button("share")
            pg.click("#send button")
            step("finish")
            assert host.s.all(
                "SELECT id FROM events WHERE kind='feedback' AND text LIKE '%Anna%'"
            )
            assert pg.locator("[data-idea]").count() == 5
            for loc in ("ja", "es", "fr", "zh", "en"):
                pg.select_option("#lang", loc)
                for i in range(5):
                    pg.click(f'[data-idea="{i}"]')
                    assert len(pg.input_value("#proposal")) > 25
                    assert pg.locator("#proposal").evaluate(
                        "e=>e===document.activeElement"
                    )
                assert "https://paper-api.alpaca.markets" in pg.input_value("#proposal")
                snap("ideas-" + loc)
            pg.fill("#proposal", "My custom edits")
            pg.click('[data-idea="1"]')
            pg.click('[data-idea="4"]')
            assert pg.input_value("#proposal") == "My custom edits"
            pg.select_option("#lang", "zh")
            assert pg.input_value("#proposal") == "My custom edits"
            pg.set_viewport_size({"width": 1300, "height": 850})
            pg.click('[data-idea="2"]')
            snap("desktop")
            pg.click('[data-idea="2"]')
            assert pg.input_value("#proposal") == "My custom edits"
            pg.select_option("#lang", "en")
            button("connect")
            pg.select_option("#connections select", "brave")
            assert pg.is_visible('#connections input[type="password"]')
            pg.fill("#connections input", "test-only-credential")
            pg.select_option("#connections select", "mwmbl")
            assert pg.input_value("#connections input") == ""
            assert not pg.is_visible("#connections input")
            snap("keys")
            pg.click("#connections .apply")
            pg.wait_for_selector("#connections", state="detached")
            assert app.state.web_search.status()["provider"] == "mwmbl"
            assert pg.input_value("#proposal") == "My custom edits"
            assert not host.s.all("SELECT * FROM goals")
            pg.goto(base + "/#connect/sample")
            pg.wait_for_selector('#connections [data-field="id"]')
            assert (
                pg.locator("#connections .credentials input[type=password]").count()
                == 2
            )
            pg.fill('#connections [data-field="id"]', temporary)
            pg.fill('#connections [data-field="secret"]', temporary[::-1])
            pg.click("#connections .apply")
            pg.wait_for_selector("#connections", state="detached")
            assert fields == {"id": temporary, "secret": temporary[::-1]}
            assert temporary not in pg.content()
            assert temporary not in pg.evaluate(
                "JSON.stringify([sessionStorage,localStorage])"
            )
            assert not host.s.all("SELECT * FROM goals")
            pg.goto(base + "/#chat")
            pg.wait_for_selector('.mine:has-text("Anna")')
            pg.fill("#msg textarea", "Bearer " + "x" * 25)
            pg.click("#msg button.primary")
            pg.wait_for_selector("#connections p[role=alert]")
            assert not host.s.all("SELECT * FROM events WHERE text LIKE '%Bearer%'")
            pg.click("#connections .dismiss")
            pg.click('[data-cmd="menu"]')
            pg.click('dialog a[href="/welcome.html"]')
            step("board")
            button("finish")
            pg.goto(base + "/welcome.html#paper")
            pg.reload()
            step("finish")
            assert "Alpaca" in pg.input_value("#proposal")
            assert pg.get_attribute('[data-idea-id="paper"]', "aria-pressed") == "true"
            assert not host.s.all("SELECT * FROM goals")
            pg.click("#skip")
            pg.wait_for_selector("#talk-open")
            pg.click("#talk-open")
            pg.click('[data-cmd="compose:goal"]')
            pg.click('[data-idea="2"]')
            assert "Monday" in pg.input_value("#direction")
            pg.click('[data-cmd="compose:chat"]')
            assert not pg.is_visible("[data-idea]")
            assert not pg.input_value("#direction")
            pg.goto(base + "/#goals")
            pg.locator('[data-cmd="goal"]').first.click()
            pg.click('#editor [data-idea="1"]')
            assert "F1" in pg.input_value("#editor textarea")
            assert not host.s.all("SELECT * FROM goals")
            pg.goto(base + "/welcome.html#goals")
            step("finish")
            pg.click('[data-idea="1"]')
            pg.fill("#proposal", "My edited target")
            host.control("root", "pause")
            pg.click("#first-goal button:not([data-idea])")
            pg.wait_for_selector('[data-cmd="goalitem:1"]')
            assert host.s.all("SELECT title FROM goals") == [
                {"title": "My edited target"}
            ]
            pg.locator('[data-cmd="goal"]').first.click()
            pg.wait_for_selector("#editor textarea")
            assert pg.locator("#editor [data-idea]").count() == 0
            assert not errors, errors
            b.close()
            print(
                "Welcome, five locales, private trial, name sharing, editable goal cards, credentials and paper goal OK"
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
