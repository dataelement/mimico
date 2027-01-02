"""Exercise the real console and account store with two isolated browser sessions."""

import os
import secrets
import shutil
import socket
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mimico.accounts import Accounts
from mimico.api import create


def bootstrap(context, base, home):
    """Sign in to a fresh test console before exercising other workflows."""
    reply = context.request.post(
        base + "/api/auth/setup",
        headers={"X-Mimico": "console"},
        data={
            "code": Accounts(home).setup_code(),
            "username": "Owner",
            "password": secrets.token_urlsafe(24),
        },
    )
    assert reply.ok and reply.json()["user"]["role"] == "admin", reply.status


@contextmanager
def console():
    # No scheduler, model requests or live data. Use the normal HTTP middleware.
    with (
        TemporaryDirectory() as home,
        patch.dict(os.environ, MIMICO_HOME=home, MIMICO_NETWORK="offline", clear=True),
        socket.socket() as sock,
    ):
        sock.bind(("127.0.0.1", 0))
        with (
            patch("mimico.engine.sandbox.available", return_value=False),
            patch("mimico.engine.harness.available", return_value=False),
        ):
            app = create(home, profile="mimico")
        config = uvicorn.Config(app, lifespan="off", log_level="error")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("Test console did not start")
                time.sleep(0.02)
            yield (
                f"http://127.0.0.1:{sock.getsockname()[1]}/",
                Accounts(home).setup_code(),
            )
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            app.state.engine.close()


def check(browser, url, code):
    owner = browser.new_context().new_page()
    member = browser.new_page(viewport={"width": 375, "height": 740})
    errors = []
    for page in (owner, member):
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_default_timeout(5000)

    def submit(page, form, name, password):
        box = page.locator("#" + form)
        box.locator("[name=username]").fill(name)
        box.locator("[name=password]").fill(password)
        if form != "login":
            box.locator("[name=confirm]").fill(password)
        box.locator("button[type=submit]").click()

    def open_account(page):
        expect(page.locator("#talk-open")).to_be_visible()
        page.locator("#menu-anchor button").click()
        page.locator('#main-menu a[href$="auth.html"]').click()
        expect(page.locator("[data-action=logout]")).to_be_visible()

    def status(page, endpoint):
        return page.request.get(
            url + "api/" + endpoint, headers={"X-Mimico": "console"}
        ).status

    owner.goto(url)
    owner.locator("[name=code]").fill(code)
    submit(owner, "setup", "Owner", secrets.token_urlsafe(24))
    open_account(owner)
    owner.locator("[data-action=users]").click()
    owner.locator("[data-action=add]").click()
    password = secrets.token_urlsafe(24)
    submit(owner, "create", "Writer", password)
    writer = owner.locator(".auth-users li").filter(has_text="Writer")
    expect(writer).to_be_visible()

    member.goto(url)
    submit(member, "login", "Writer", password)
    open_account(member)
    expect(member.locator("[data-action=users]")).to_have_count(0)
    assert status(member, "auth/users") == 403
    assert status(member, "state") == 200
    member.locator(".auth-back").click()
    expect(member.locator("#talk-open")).to_be_visible()

    expect(member.locator('#main-menu a[href="#settings"]')).to_have_count(0)
    member.goto(url + "#settings")
    expect(member).to_have_url(url + "#home")
    member.goto(url + "#chat")
    member.fill("#msg textarea", "A shared observation")
    member.click("#msg button.primary")
    expect(member.locator("#talk .bubble.mine:not([data-delivery])")).to_contain_text(
        "A shared observation"
    )
    viewer = owner.context.new_page()
    viewer.goto(url + "#chat")
    expect(viewer.locator("#talk .bubble:not(.mine) small strong")).to_have_text(
        "Writer"
    )
    viewer.close()

    writer.locator("button").click()
    owner.once("dialog", lambda dialog: dialog.accept())
    owner.locator("[data-action=revoke]").click()
    expect(writer).to_be_visible()
    assert status(member, "state") == 401
    expect(member.locator("#login")).to_be_visible(timeout=10000)
    owner.locator("[data-action=account]").click()
    owner.locator("[data-action=logout]").click()
    expect(owner.locator("#login")).to_be_visible()
    assert status(owner, "state") == 401
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        with console() as setup:
            check(browser, *setup)
        browser.close()
    print("Setup, login, role checks, session revocation and logout passed.")
