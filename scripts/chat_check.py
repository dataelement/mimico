"""Exercise both chat surfaces offline. All routes, including POSTs, are mocked."""

import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1/"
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
    events, held, errors = [], [], []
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
                    environment=[],
                    examples=[],
                )
            )
        elif req.method == "POST" and path == "api/action/feedback":
            held.append(route)  # Release explicitly after checking the optimistic UI.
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
    assert not held and not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        for home in (True, False):
            check(browser, home)
        browser.close()
    print("Home and full chat verified offline")
