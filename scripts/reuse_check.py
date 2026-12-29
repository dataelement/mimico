"""Verify credential reuse in the real chat and tools screens, entirely offline."""

import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1/"
FILES = {
    prefix + path.relative_to(base).as_posix(): path
    for prefix, base in (("", ROOT / "web"), ("examples/ui/", ROOT / "examples/ui"))
    for path in base.rglob("*")
    if path.suffix in {".html", ".css", ".js", ".svg"}
}


def check(browser, lang):
    page = browser.new_page(offline=True, service_workers="block")
    page.set_default_timeout(4500)
    page.set_viewport_size({"width": 360, "height": 660})
    page.add_init_script(f"localStorage.setItem('mimico.language', '{lang}')")
    replies, errors = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    service = {"id": "service/clock", "label": "Clock", "revision": "s1"}
    tool = {"id": "tool/time", "label": "<b>Clock</b>", "revision": "t2"}
    connection = {
        "name": "forecast",
        "title": "Forecast",
        "description": "Read the weekly forecast",
        "revision": "r1",
        "method": "GET",
        "url": "https://data.example.org/v1/week",
        "fields": [{"header": "X-Key", "scheme": "raw"}],
        "connected": False,
        "requested": True,
        "credential_sources": [service, tool],
    }
    endpoint = "api/tool-connections/forecast"

    def respond(route):
        req = route.request
        path = req.url.removeprefix(URL).split("?")[0] or "index.html"
        if req.method == "GET" and path in FILES:
            route.fulfill(path=FILES[path])
        elif req.method == "GET" and path == "api/state":
            route.fulfill(
                json={
                    "model": "fixture",
                    "agents": [{"id": "root", "name": "Mimico", "status": "idle"}],
                    "events": [],
                    "goals": [],
                    "assets": [],
                    "environment": [],
                    "tool_connections": [connection],
                    "examples": [],
                }
            )
        elif req.method == "POST" and path == endpoint and replies:
            status = replies.pop()
            route.fulfill(
                status=status, json={} if status == 200 else {"detail": "sensitive"}
            )
        else:
            errors.append("Unexpected request " + path)
            route.abort()

    page.route("**/*", respond)
    page.goto(URL + "#chat")
    connect = page.locator('[data-cmd="tool-connect:forecast"]')
    revoke = page.locator('[data-cmd="tool-revoke:forecast"]')
    form = page.locator("#tool-credentials")
    picker = form.locator("select")
    inputs = form.locator("input")
    submit = form.locator("[type=submit]")

    def post(expected, status=200):
        replies.append(status)
        with page.expect_response(URL + endpoint) as response:
            submit.click()
        assert response.value.request.post_data_json == {"revision": "r1", **expected}
        if status == 200:
            expect(form).to_have_count(0)
        else:
            expect(form.locator('[role="alert"]')).to_be_visible()
            assert "sensitive" not in page.content()

    connect.click()
    expect(picker).to_have_value("")
    expect(submit).to_be_disabled()
    expect(inputs).to_have_count(0)
    expect(form.locator(".tool-endpoint b")).to_have_text("GET")
    expect(form.locator(".tool-endpoint span")).to_have_text(connection["url"])
    picker.select_option("manual")
    inputs.fill("discard-me")
    picker.select_option(tool["id"])
    expect(inputs).to_have_count(0)
    expect(form.locator(".credential-reuse")).to_contain_text(tool["label"])
    expect(form.locator(".credential-reuse b")).to_have_count(0)
    assert form.evaluate("el => el.scrollWidth <= el.clientWidth")
    assert not errors
    picker.select_option(service["id"])
    # Another tab rotated credentials while this dialog was still open.
    service.update(label="Replacement", revision="s2")
    with page.expect_response(URL + "api/state"):
        post({"reuse": service["id"], "source_revision": "s1"}, 409)
    expect(picker).not_to_contain_text("Replacement")
    page.keyboard.press("Escape")
    connect.click()
    expect(picker).to_contain_text("Replacement")
    picker.select_option(service["id"])
    connection.update(
        requested=False,
        connected=True,
        credential_source={"id": service["id"], "label": service["label"]},
        credential_sources=[service, tool],
    )
    post({"reuse": service["id"], "source_revision": "s2"})
    expect(page.locator(".tool-request")).to_have_count(0)
    page.goto(URL + "#tools")
    expect(page.locator(".credential-origin")).to_contain_text(service["id"])
    connect.click()
    expect(picker).not_to_contain_text("Replacement")
    page.keyboard.press("Escape")
    revoke.click()
    expect(form).to_contain_text(service["label"])
    expect(form.locator("input,select")).to_have_count(0)
    connection.pop("credential_source")
    connection.update(connected=False, credential_sources=[tool])
    post({"clear": True})
    expect(revoke).to_have_count(0)
    connect.click()
    expect(picker).to_have_value(tool["id"])
    expect(submit).to_be_enabled()
    expect(inputs).to_have_count(0)
    picker.select_option("manual")
    expect(inputs).to_have_value("")
    inputs.fill("manual-fixture")
    connection.update(connected=True, dependents=["sibling"])
    post({"fields": {"X-Key": "manual-fixture"}})
    expect(revoke).to_be_visible()
    for action in [connect, revoke]:
        action.click()
        expect(form.locator(".credential-dependents")).to_have_text("sibling")
        page.keyboard.press("Escape")
    assert not replies and not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        for language in ("en", "zh", "ja", "es", "fr"):
            check(browser, language)
        browser.close()
    print("Credential reuse verified offline in all five languages")
