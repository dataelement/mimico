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
from scripts.accounts_check import bootstrap

KEY = "#connections .single input[type=password]"
MODEL_URL = "#connections input[name=base]"
MODEL_ID = "#connections input[name=model]"


def check_model_link(pg, base, host):
    """Start without model settings and exercise the human-only connection link."""
    posts = []

    def record(request):
        if request.url == base + "/api/connections" and request.method == "POST":
            posts.append(request.post_data_json)

    def open_model():
        pg.goto(base + "/#connect/model")
        pg.wait_for_selector(MODEL_URL)
        assert pg.input_value("#connections select") == "model"
        assert pg.is_editable(MODEL_URL) and pg.is_editable(MODEL_ID)
        assert pg.input_value(KEY) == ""

    def apply(url, model, key):
        pg.fill(KEY, key)
        pg.click("#connections .apply")
        pg.wait_for_selector("#connections", state="detached")
        assert posts[-1] == dict(provider="model", base=url, model=model, key=key)
        assert host.model.base == url and host.model.model == model
        assert host.model.key == key
        assert key not in pg.content()
        assert key not in pg.evaluate("JSON.stringify([sessionStorage,localStorage])")

    pg.on("request", record)
    pg.set_viewport_size({"width": 350, "height": 750})
    open_model()
    assert pg.input_value(MODEL_URL) == pg.input_value(MODEL_ID) == ""
    assert not pg.is_visible("#connections .remove")
    assert pg.locator("#connections").evaluate("d => d.scrollWidth <= d.clientWidth+1")
    first, second = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    url = "https://first.example/v1"
    pg.fill(MODEL_URL, url + "/chat/completions")
    pg.fill(MODEL_ID, "test-first")
    pg.fill(KEY, first)
    pg.click("#connections .apply")
    assert pg.inner_text("#connections small[role=alert]").strip()
    assert not posts and host.model is None
    pg.fill(MODEL_URL, url)
    assert pg.input_value(KEY) == ""
    apply(url, "test-first", first)

    open_model()
    assert pg.input_value(MODEL_URL) == url
    assert pg.input_value(MODEL_ID) == "test-first"
    assert pg.is_visible("#connections .remove")
    # Never carry an existing or partly entered key to a different destination.
    pg.fill(KEY, first)
    url = "https://second.example/v1"
    pg.fill(MODEL_URL, url)
    assert pg.input_value(KEY) == ""
    pg.fill(KEY, first)
    pg.fill(MODEL_ID, "test-second")
    assert pg.input_value(KEY) == ""
    assert pg.locator(KEY).evaluate("el => el.validity.valueMissing")
    if pg.is_enabled("#connections .apply"):
        pg.click("#connections .apply")
    assert pg.is_visible(KEY)
    assert len(posts) == 1 and host.model.key == first
    apply(url, "test-second", second)

    open_model()
    assert pg.input_value(MODEL_URL) == url
    assert pg.input_value(MODEL_ID) == "test-second"
    pg.click("#connections .remove")
    pg.wait_for_selector("#connections", state="detached")
    assert len(posts) == 3 and posts[-1] == dict(provider="model", clear=True)
    assert host.model is None
    open_model()
    assert not pg.is_visible("#connections .remove")
    assert not host.s.all("SELECT * FROM goals")


def check(out, *, preset=True):
    model = Model()
    first_guess = threading.Event()

    def start_guessing():
        assert first_guess.wait(15)
        return guess("alan", strategy="先试几个常见字母。")

    model.steps = [
        start_guessing,
        {"role": "assistant", "content": "再试一次？"},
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
        if not preset:
            for key in ("MIMICO_MODEL", "OPENAI_BASE_URL", "OPENAI_API_KEY"):
                del os.environ[key]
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
            bootstrap(pg.context, base, home)
            pg.set_default_timeout(30000)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            if not preset:
                check_model_link(pg, base, host)
                assert not errors, errors
                b.close()
                print(
                    "Model direct link, empty configuration, edits, key rotation and removal OK"
                )
                return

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
            step("language")
            assert pg.locator("[data-language]").count() == 5
            assert not pg.is_visible("#lang")
            assert not pg.is_visible('[data-act="connect"]')
            snap("languages")
            pg.set_viewport_size({"width": 350, "height": 750})
            snap("languages-mobile")
            for loc in ("ja", "es", "fr", "en"):
                pg.click(f'[data-language="{loc}"]')
                step("intro")
                assert pg.input_value("#lang") == loc
                assert pg.evaluate("localStorage.getItem('mimico.language')") == loc
                pg.evaluate("localStorage.removeItem('mimico.language')")
                pg.reload()
                step("language")
            pg.click('[data-language="zh"]')
            step("intro")
            assert pg.input_value("#lang") == "zh"
            pg.reload()
            step("intro")
            assert pg.locator("html").get_attribute("lang") == "zh-CN"
            assert pg.inner_text("h1") == "先接入模型"
            pg.select_option("#lang", "en")
            pg.set_viewport_size({"width": 1300, "height": 820})
            assert not pg.is_visible('[data-act="name"]')
            snap("config")
            button("connect")
            pg.wait_for_selector(KEY)
            assert pg.input_value("#connections select") == "model"
            assert pg.input_value(MODEL_URL) == "https://gateway.example/v1"
            assert pg.input_value(MODEL_ID) == "test-gateway"
            temporary = secrets.token_urlsafe(24)
            pg.fill(KEY, temporary)
            pg.click("#connections .apply")
            pg.wait_for_selector('[data-act="name"]')
            assert host.model.model == "test-gateway" and host.model.key == temporary
            assert temporary not in pg.content()
            assert temporary not in pg.evaluate(
                "JSON.stringify([sessionStorage,localStorage])"
            )
            model.model = host.model.model
            host.model = model
            snap("intro")
            assert pg.locator("html").get_attribute("lang") == "en"
            pg.set_viewport_size({"width": 350, "height": 750})
            for loc in ("ja", "es", "fr", "zh", "en"):
                pg.select_option("#lang", loc)
                snap("intro-" + loc)
            button("name")
            for loc in ("ja", "es", "fr", "zh", "en"):
                pg.select_option("#lang", loc)
                assert pg.is_visible("#purpose")
                snap("name-" + loc)
            pg.set_viewport_size({"width": 1300, "height": 820})
            snap("name-desktop")
            pg.set_viewport_size({"width": 350, "height": 750})
            pg.fill("#nickname", "test123")
            pg.click("#name button")
            assert pg.inner_text("#error")
            pg.fill("#nickname", "Anna")
            pg.select_option("#lang", "zh")
            assert pg.input_value("#nickname") == "Anna"
            pg.click("#name button")
            step("grant")
            snap("grant")
            assert not model.inputs
            assert "Anna" not in pg.input_value("#goal")
            assert "猜出" in pg.input_value("#goal")
            pg.fill("#goal", "Guess my name")
            pg.select_option("#lang", "ja")
            pg.select_option("#lang", "zh")
            assert pg.input_value("#goal") == "Guess my name"
            pg.click("#grant button")
            step("board")
            assert pg.inner_text(".game-info bdi") == "test-gateway"
            assert "本地模型" not in pg.inner_text("#step")
            assert not pg.is_visible(".strategy")
            snap("waiting-for-guess")
            first_guess.set()
            pg.wait_for_selector('[data-act="continue"]')
            assert pg.locator(".marks span").all_text_contents() == ["✓", "×", "×", "×"]
            assert pg.locator(".tiles .hit").count() == 1
            assert pg.inner_text(".game-info bdi") == model.model
            assert "先试几个常见字母。" in pg.inner_text(".strategy")
            assert "Simplified Chinese" in str(model.inputs[0][1])
            assert pg.locator(".log dd").all_text_contents() == ["3", "+1", "A___"]
            snap("wait")
            pg.reload()
            step("board")
            pg.select_option("#lang", "en")
            button("continue")
            pg.wait_for_selector('[data-act="share"]')
            assert "in English" in str(model.inputs[-1][1])
            newest = pg.locator(".log details").first
            assert newest.locator("dd").all_text_contents() == ["1 / 1", "+3", "ANNA"]
            assert newest.locator(".strategy").count() == 0
            snap("won")
            pg.click("[data-round='1'] summary")
            for loc in ("ja", "es", "fr", "zh", "en"):
                pg.select_option("#lang", loc)
                assert pg.is_visible("[data-round='1'] .strategy")
                snap("history-" + loc)
            assert "Anna" in pg.inner_text("h1")
            assert not host.s.all("SELECT id FROM events WHERE kind='feedback'")
            button("share")
            pg.fill("#text", "You can call me Anna.")
            pg.select_option("#lang", "fr")
            assert pg.input_value("#text") == "You can call me Anna."
            pg.select_option("#lang", "en")
            pg.click("#send button")
            step("finish")
            assert host.s.all(
                "SELECT id FROM events WHERE kind='feedback' AND text LIKE '%Anna%'"
            )
            assert pg.locator("[data-idea]").count() == 6
            for loc in ("ja", "es", "fr", "zh", "en"):
                pg.select_option("#lang", loc)
                for i in range(6):
                    pg.click(f'[data-idea="{i}"]')
                    assert len(pg.input_value("#proposal")) > 25
                    assert pg.locator("#proposal").evaluate(
                        "e=>e===document.activeElement"
                    )
                    if i == 4:
                        assert "https://paper-api.alpaca.markets" in pg.input_value(
                            "#proposal"
                        )
                assert "X" in pg.input_value("#proposal")
                snap("ideas-" + loc)
            pg.fill("#proposal", "My custom edits")
            pg.click('[data-idea="1"]')
            pg.click('[data-idea-id="x"]')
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
            assert pg.is_visible(KEY)
            assert not pg.is_visible(MODEL_URL) and not pg.is_visible(MODEL_ID)
            pg.fill(KEY, "test-only-credential")
            pg.select_option("#connections select", "mwmbl")
            assert pg.input_value(KEY) == ""
            assert not pg.is_visible(KEY)
            switch = pg.get_by_role("switch", name="Use Mwmbl")
            apply = pg.locator("#connections .apply")
            assert not switch.is_checked() and apply.is_disabled()
            switch.check()
            assert apply.is_enabled() and "Apply" in pg.inner_text("#search-status")
            pg.select_option("#connections select", "brave")
            assert not switch.is_visible() and apply.is_enabled()
            pg.select_option("#connections select", "mwmbl")
            assert not switch.is_checked() and apply.is_disabled()
            switch.press("Space")
            assert app.state.web_search.status()["provider"] == "off"
            snap("keys")
            with pg.expect_request(base + "/api/connections") as request:
                apply.click()
            assert request.value.post_data_json == {"provider": "mwmbl"}
            pg.wait_for_selector("#connections", state="detached")
            assert app.state.web_search.status()["provider"] == "mwmbl"
            pg.set_viewport_size({"width": 350, "height": 750})
            button("connect")
            pg.select_option("#connections select", "mwmbl")
            assert switch.is_checked() and apply.is_disabled()
            assert pg.locator("#connections").evaluate(
                "d => d.scrollWidth <= d.clientWidth+1"
            )
            snap("search-mobile")
            switch.uncheck()
            assert app.state.web_search.status()["provider"] == "mwmbl"
            switch.check()
            assert apply.is_disabled()
            switch.uncheck()
            with pg.expect_request(base + "/api/connections") as request:
                apply.click()
            assert request.value.post_data_json == {"provider": "off"}
            pg.wait_for_selector("#connections", state="detached")
            assert app.state.web_search.status()["provider"] == "off"
            pg.set_viewport_size({"width": 1300, "height": 850})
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
            pg.click('#main-menu a[href="/welcome.html"]')
            step("board")
            button("finish")
            pg.goto(base + "/welcome.html#x")
            pg.reload()
            step("finish")
            assert "X" in pg.input_value("#proposal")
            assert pg.get_attribute('[data-idea-id="x"]', "aria-pressed") == "true"
            assert not host.s.all("SELECT * FROM goals")
            snap("x-card")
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
                "Welcome, five locales, private trial, name sharing, editable goal cards, credentials, X and paper goals OK"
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
    check(None, preset=False)
    check(path)
