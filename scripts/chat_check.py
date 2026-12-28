"""Exercise both chat surfaces offline. All routes, including POSTs, are mocked."""

import shutil
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1/"
SIGN_IN = "https://login.example.org/authorize"
ANSWER = """## Summary

把**「示例」**改为

- First
- Second

| Item | Value |
| --- | --- |
| Count | 2 |

```python
print("<ok>")
```

<button data-cmd="close">Not a control</button>

[Unsafe](javascript:void(0))
"""


def check(browser, home):
    page = browser.new_page(offline=True, service_workers="block")
    page.set_default_timeout(5000)
    events, held, errors, connections = [], [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    files = {
        prefix + path.relative_to(base).as_posix(): path
        for prefix, base in (("", ROOT / "web"), ("examples/ui/", ROOT / "examples/ui"))
        for path in base.rglob("*")
        if path.suffix in {".html", ".css", ".js", ".svg"}
    }

    def respond(route):
        req = route.request
        path = req.url.removeprefix(URL).split("?")[0] or "index.html"
        if req.method == "GET" and path in files:
            route.fulfill(path=files[path])
        elif req.method == "GET" and path == "api/state":
            route.fulfill(
                json=dict(
                    model="fixture",
                    agents=[dict(id="root", name="Mimico", status="idle")],
                    events=events,
                    goals=[],
                    assets=[],
                    environment=[
                        {"name": c["name"], "description": "duplicate"}
                        for c in connections
                    ],
                    tool_connections=connections,
                    examples=[],
                )
            )
        elif req.method == "POST" and path in {
            "api/action/feedback",
            "api/tool-connections/weather",
            "api/tool-connections/weather/oauth/start",
            "api/tool-connections/linked",
        }:
            held.append(route)  # Release explicitly after checking the optimistic UI.
        elif req.method == "GET" and path == SIGN_IN:
            route.fulfill(content_type="text/html", body="<h1>Mock sign-in</h1>")
        else:
            errors.append("Unexpected request " + path)
            route.abort()

    page.route("**/*", respond)
    page.goto(URL if home else URL + "#chat")
    if home:
        page.click("#talk-open")
    field = page.locator("#direction" if home else "#msg textarea")
    mine = page.locator(".bubble.mine")

    def submit(text):
        field.fill(text)
        with page.expect_request(URL + "api/action/feedback"):
            if home:
                field.press("Enter")
            else:
                page.click("#msg button.primary")
        expect(page.locator(".bubble.mine[data-delivery=sending]")).to_have_count(1)
        expect(field).to_have_value("")
        field.fill("next draft")
        assert len(held) == 1
        post = held.pop()
        assert post.request.post_data_json == {"agent": "root", "text": text}
        return post

    text = "**literal** <b>user text</b>"
    post = submit(text)
    expect(mine).to_contain_text(text)
    expect(mine.locator("small > strong")).to_have_text("You")
    expect(mine.locator("div b, div strong, .markdown")).to_have_count(0)
    # Exercise both orderings of a server event and its POST acknowledgement.
    if not home:
        post.fulfill(json={"queued": True, "event_id": 41})
        expect(page.locator(".mine[data-delivery]")).to_have_count(0)
        expect(mine).to_have_count(1)
    events.extend(
        [
            dict(id=42, ts=1700000001, kind="answer", agent="root", text=ANSWER),
            dict(id=41, ts=1700000000, kind="feedback", agent="root", text=text),
        ]
    )
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    reply = page.locator(".bubble .markdown")
    expect(reply.locator("h2")).to_have_text("Summary")
    expect(mine).to_have_count(1)
    if home:
        post.fulfill(json={"queued": True, "event_id": 41})
    expect(reply.locator("strong")).to_have_text("「示例」")
    expect(reply.locator("ul li")).to_have_text(["First", "Second"])
    expect(reply.locator("table tbody td")).to_have_text(["Count", "2"])
    expect(reply.locator("pre code")).to_have_text('print("<ok>")')
    expect(reply.locator("button, [data-cmd], script, a")).to_have_count(0)
    expect(mine).to_have_count(1)
    expect(field).to_have_value("next draft")

    submit("recover me").fulfill(status=400, json={"detail": "Not accepted"})
    failed = page.locator(".bubble.mine[data-delivery=unconfirmed]")
    edit = failed.locator('[data-cmd^="edit-message:"]')
    edit.click()
    expect(field).to_have_value("next draft")
    field.fill("")
    edit.click()
    expect(field).to_have_value("recover me")
    expect(failed).to_have_count(0)
    expect(mine).to_have_count(1)
    events[:0] = [
        dict(id=45, ts=1700000004, kind="error", agent="root", text="Connection lost"),
        dict(
            id=44,
            ts=1700000003,
            kind="goal",
            agent="root",
            author="root",
            text="目标 #1 · done · Review",
        ),
        dict(
            id=43,
            ts=1700000002,
            kind="goal",
            agent="root",
            author="human",
            text="目标 #1 · Review",
        ),
    ]
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".bubble.system.error")).to_contain_text("Connection lost")
    expect(page.locator(".bubble > small > strong")).to_have_text(
        ["You", "Mimico", "You", "Mimico", "Error"]
    )
    for width in (1360, 390):
        page.set_viewport_size({"width": width, "height": 830})
        layout = page.locator(".bubble").evaluate_all("""nodes => nodes.map(n => {
            const r = n.getBoundingClientRect(), parent = n.parentElement;
            const frame = parent.getBoundingClientRect();
            const l = r.left - frame.left, right = frame.right - r.right;
            return [Math.abs(l-right) < 12 ? 'center' : l > right ? 'right' : 'left',
                    getComputedStyle(n).backgroundColor, n.scrollWidth <= n.clientWidth + 1];
        })""")
        assert [p[0] for p in layout] == ["right", "left", "right", "left", "center"], (
            layout
        )
        assert layout[0][1] != layout[1][1]
        assert all(p[2] for p in layout), layout
    check_tools(page, home, events, held, connections, field)
    check_oauth(page, home, held, connections)
    assert not held and not errors, errors
    page.close()


def check_tools(page, home, events, held, connections, field):
    events[:] = [
        {
            "id": 47,
            "ts": 1700000100,
            "kind": "answer",
            "agent": "root",
            "text": "I found a forecast service for the route. Please connect it below so I can check the conditions each morning.",
        },
        {
            "id": 46,
            "ts": 1700000090,
            "kind": "feedback",
            "agent": "root",
            "text": "Can you keep an eye on the weather for my bike commute?",
        },
    ]
    connections.append(
        {
            "name": "weather",
            "revision": "r1",
            "method": "POST",
            "url": "https://data.example.org/v1/forecast",
            "title": "Local forecast",
            "description": "Get the hourly forecast",
            "connected": False,
            "requested": True,
            "persistent": home,
            "fields": [
                {"header": "Authorization", "scheme": "bearer"},
                {"header": "X-Api-Key", "scheme": "raw"},
            ],
        }
    )
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    card = page.locator(".tool-request")
    expect(card.locator("strong")).to_have_text("data.example.org")
    expect(card.locator(".tool-endpoint")).to_contain_text("POST")
    connect = page.locator('[data-cmd="tool-connect:weather"]')
    expect(connect).to_have_text("Connect weather")
    for width, height in ((1512, 850), (390, 844), (320, 360), (850, 390)):
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate("""async () => {
          await new Promise(resolve => requestAnimationFrame(()=>requestAnimationFrame(resolve)));
          const chat = document.querySelector('#transcript');
          if(chat) chat.scrollTop = chat.scrollHeight;
          else window.scrollTo(0, document.body.scrollHeight);
        }""")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if home:
            frame = page.locator("#island-chat").bounding_box()
            if width == 1512:
                assert frame["width"] >= 750 and frame["height"] >= 700
            assert frame["y"] >= 0 and frame["y"] + frame["height"] <= height
            assert page.locator("#transcript").bounding_box()["height"] >= 80
        elif width == 1512:
            assert page.locator("#talk").bounding_box()["width"] >= 1200
        expect(field).to_be_in_viewport()
        expect(connect).to_be_in_viewport()
        assert (
            connect.bounding_box()["y"] + connect.bounding_box()["height"]
            <= field.bounding_box()["y"]
        )
    page.set_viewport_size({"width": 390, "height": 844})
    connect.click()
    form = page.locator("#tool-credentials")
    expect(form.locator(".tool-endpoint")).to_contain_text(
        "https://data.example.org/v1/forecast"
    )
    expect(form).to_contain_text("Get the hourly forecast")
    expect(form).to_contain_text("Bearer")
    expect(form).to_contain_text("encrypted" if home else "restarts")
    expect(form.locator("input[type=password]")).to_have_count(2)
    api = URL + "api/tool-connections/weather"
    dummy = "fixture-credential"

    def submit_connection(status=200, clear=False):
        if not clear:
            form.get_by_label("Access token").fill(dummy)
            form.get_by_label("X-Api-Key").fill("second-test-key")
        with page.expect_request(api):
            form.locator('[type="submit"]').click()
        expected = (
            {"clear": True}
            if clear
            else {"fields": {"Authorization": dummy, "X-Api-Key": "second-test-key"}}
        )
        post = held.pop()
        assert post.request.post_data_json == {"revision": "r1", **expected}
        assert all(not x.input_value() for x in form.locator("input").all())
        if status == 200:
            connections[0].update(connected=not clear, requested=False)
        post.fulfill(status=status, json={} if status == 200 else {"detail": dummy})

    submit_connection(400)
    expect(form.locator('[role="alert"]')).to_be_visible()
    assert dummy not in page.content()
    assert page.evaluate(
        "s => !JSON.stringify([sessionStorage, localStorage]).includes(s)", dummy
    )
    submit_connection()
    expect(card).to_have_count(0)
    expect(form).to_have_count(0)
    expect(field).to_have_value("recover me")
    page.goto(URL + "#tools")
    expect(page.locator(".tool-connection")).to_have_count(1)
    expect(page.locator("#view")).not_to_contain_text("duplicate")
    expect(connect).to_have_text("Replace credentials")
    connect.click()
    expect(form.locator("input").first).to_have_value("")
    submit_connection()
    expect(form).to_have_count(0)
    page.locator('[data-cmd="tool-revoke:weather"]').click()
    expect(form.locator("input")).to_have_count(0)
    submit_connection(clear=True)
    expect(connect).to_have_text("Connect weather")
    connections[0].update(
        requested=True, title="<b>unsafe</b>", description='<a data-cmd="close">bad</a>'
    )
    page.goto(URL + "#chat")
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(card.locator("h3")).to_have_text("<b>unsafe</b>")
    expect(card.locator("h3 b")).to_have_count(0)
    connect.click()
    expect(form.locator("a")).to_have_count(0)
    form.locator('[data-cmd="close"]').click()
    with page.expect_request(api):
        card.locator('[data-cmd="tool-decline:weather"]').click()
    decline = held.pop()
    assert decline.request.post_data_json == {"revision": "r1", "clear": True}
    connections[0].update(requested=False)
    decline.fulfill(json={})
    expect(card).to_have_count(0)
    if home:
        connections[0].update(requested=True, title="Forecast")
        for locale, label in [
            ("zh", "连接 weather"),
            ("ja", "weather を接続"),
            ("es", "Conectar weather"),
            ("fr", "Connecter weather"),
        ]:
            page.evaluate(
                "lang => localStorage.setItem('mimico.language',lang)", locale
            )
            page.reload()
            expect(connect).to_have_text(label)
            connect.click()
            expect(form.locator("[type=submit]")).to_have_text(label)
            expect(form.locator("input[type=password]")).to_have_count(2)
            assert form.evaluate("f => f.scrollWidth <= f.clientWidth")
            page.keyboard.press("Escape")
            expect(form).to_have_count(0)


def check_oauth(page, home, held, connections):
    """Exercise the credential form, browser handoff and account sharing offline."""
    primary = connections[0]
    primary.pop("fields")
    auth = {
        "authorization_url": SIGN_IN,
        "token_url": "https://token.example.org/token",
        "client_auth": "basic" if home else "none",
        "scopes": ["sample.read", "offline_access", "<em>text</em>"],
    }
    callback = "oauth/callback/" + "5" * 24
    primary.update(
        title="Local forecast",
        description="Check the hourly forecast",
        revision="oauth",
        requested=True,
        oauth2=auth,
        redirect_path="/" + callback,
    )
    page.evaluate("localStorage.setItem('mimico.language', 'en')")
    page.goto(URL + ("#home" if home else "#chat"))
    page.reload()
    if home:
        page.locator("#talk-open").click()
    page.locator('[data-cmd="tool-connect:weather"]').click()
    form = page.locator("#tool-credentials")
    submit = form.locator('[type="submit"]')
    expect(form.locator(".oauth-redirect code")).to_have_text(URL + callback)
    expect(form.locator(".oauth-provider strong")).to_have_text(
        ["login.example.org", "token.example.org"]
    )
    expect(form.locator(".oauth-tags code")).to_have_text(auth["scopes"])
    expect(form.locator("em")).to_have_count(0)
    expect(form.locator("input[type=password]")).to_have_count(int(home))
    for width in (320, 1512):
        page.set_viewport_size({"width": width, "height": 800})
        assert form.evaluate("f => f.scrollWidth <= f.clientWidth")
    page.evaluate("""Object.defineProperty(navigator, 'clipboard', {
        value: {writeText: async value => {window.copied = value;}}
    })""")
    form.locator(".oauth-redirect button").click()
    assert page.evaluate("window.copied") == URL + callback
    api = URL + "api/tool-connections/weather/oauth/start"
    secret = "dummy-secret" if home else ""

    def start(target):
        form.get_by_label("Client ID").fill("client-id")
        if secret:
            form.get_by_label("Client Secret").fill(secret)
        with page.expect_request(api):
            submit.click()
        post = held.pop()
        assert post.request.post_data_json == {
            "revision": "oauth",
            "client_id": "client-id",
            "client_secret": secret,
        }
        assert all(not x.input_value() for x in form.locator("input").all())
        post.fulfill(json={"authorization_url": target})

    url = (
        SIGN_IN + "?" + urlencode({"redirect_uri": URL + callback, "state": "fixture"})
    )
    for bad in [
        url.replace("login.", "elsewhere."),
        url.replace("authorize", "other"),
        url.replace("callback", "wrong"),
    ]:
        start(bad)
        expect(form.locator('[role="alert"]')).to_be_visible()
        assert "dummy-secret" not in page.content()
    start(url)
    expect(page.locator("h1")).to_have_text("Mock sign-in")
    assert page.url == url
    for status, message in (
        ("denied", "Access denied"),
        ("error", "Authorization failed"),
        ("success", "Authorization complete"),
    ):
        primary.update(connected=status == "success")
        page.goto(URL + "#oauth/" + status)
        expect(page.locator("#toast")).to_contain_text(message)
        assert page.url == URL + "#tools"
    assert page.evaluate(
        "!JSON.stringify([sessionStorage,localStorage]).includes('dummy-secret')"
    )
    linked = dict(
        primary,
        name="linked",
        title="Another operation",
        url="https://data.example.org/v1/report",
        revision="linked1",
        connected=False,
        source_connected=False,
        scopes=auth["scopes"],
        oauth2={"connection": "weather"},
    )
    connections.append(linked)
    page.reload()
    link = page.locator('[data-cmd="tool-connect:linked"]')
    link.click()
    expect(form).to_contain_text("Connect weather first")
    expect(submit).to_be_hidden()
    page.keyboard.press("Escape")
    linked.update(source_connected=True, revision="linked2")
    page.reload()
    link.click()
    expect(form).to_contain_text("account connected to weather")
    expect(form.locator("input")).to_have_count(0)
    with page.expect_request(URL + "api/tool-connections/linked"):
        submit.click()
    post = held.pop()
    assert post.request.post_data_json == {"revision": "linked2", "approve": True}
    linked.update(connected=True)
    primary.update(dependents=["linked"])
    post.fulfill(json={"ok": True})
    expect(link).to_have_count(0)
    expect(page.locator('[data-cmd="tool-revoke:linked"]')).to_be_visible()
    for action in ["connect", "revoke"]:
        page.locator(f'[data-cmd="tool-{action}:weather"]').click()
        expect(form).to_contain_text("also disconnect")
        expect(form).to_contain_text("linked")
        page.keyboard.press("Escape")


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        for home in (True, False):
            check(browser, home)
        browser.close()
    print("Home and full chat verified offline")
