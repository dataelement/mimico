"""Exercise the image composers offline, including optimistic delivery and reload."""

import base64
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1/"


def transfer(field, kind, url):
    """Dispatch an actual File through the browser's paste/drop data structures."""
    field.evaluate(
        """(field, [kind, url]) => {
          const [prefix, body] = url.split(',');
          const type = prefix.slice(5, -7);
          const data = new DataTransfer();
          const raw = Uint8Array.from(atob(body), c => c.charCodeAt(0));
          data.items.add(new File([raw], 'attachment.' + type.split('/')[1], {type}));
          const event = kind === 'drop'
            ? new DragEvent('drop', {dataTransfer: data, cancelable: true, bubbles: true})
            : new ClipboardEvent('paste', {clipboardData: data, cancelable: true, bubbles: true});
          field.dispatchEvent(event);
        }""",
        [kind, url],
    )


def check(browser, home):
    page = browser.new_page(
        offline=True, service_workers="block", reduced_motion="reduce"
    )
    page.set_default_timeout(5000)
    errors, held, events, reads = [], [], [], []
    images = {}
    page.on("pageerror", lambda error: errors.append(str(error)))
    agents = [
        {"id": "root", "name": "Mimico", "status": "idle", "runtime": "dsh"},
        {
            "id": "a",
            "name": "Local",
            "parent": "root",
            "status": "idle",
            "runtime": "native",
        },
        {
            "id": "b",
            "name": "External",
            "parent": "root",
            "status": "idle",
            "runtime": "codex",
        },
    ]
    state = {
        "model": "fixture",
        "agents": agents,
        "events": events,
        "goals": [],
        "assets": [],
        "environment": [],
        "examples": [],
        "connections": True,
    }

    def respond(route):
        req = route.request
        url = urlsplit(req.url)
        name = url.path.lstrip("/") or "index.html"
        if url.netloc != "127.0.0.1":
            errors.append("Unexpected origin: " + url.netloc)
            return route.abort()
        if name.startswith("api/") and req.headers.get("x-mimico") != "console":
            errors.append("Missing console header: " + name)
            return route.abort()
        if req.method == "GET" and name == "api/state":
            return route.fulfill(json=state)
        if req.method == "GET" and name.startswith("api/images/"):
            key = name.removeprefix("api/images/")
            if key in images:
                reads.append((key, url.query))
                header, content = images[key].split(",")
                return route.fulfill(
                    content_type=header[5:-7], body=base64.b64decode(content)
                )
        if req.method == "POST" and name == "api/chat":
            held.append(route)
            return
        if req.method == "GET":
            base = ROOT if name.startswith("examples/ui/") else ROOT / "web"
            path = (base / name).resolve()
            if path.is_relative_to(base) and path.is_file():
                return route.fulfill(path=path)
        errors.append(f"Unexpected {req.method} {name}")
        route.abort()

    page.route("**/*", respond)
    page.goto(URL + ("#home" if home else "#chat"))
    if home:
        page.click("#talk-open")
    form = page.locator("#intention" if home else "#msg")
    field = form.locator("textarea")
    tray = form.locator(".image-tray .image-preview img")
    sent = page.locator(".bubble.mine .image-preview img")
    picker = form.locator("button.attach-image")
    png, jpeg, webp = page.evaluate("""() => ['png', 'jpeg', 'webp'].map((ext, i) => {
        const canvas = document.createElement('canvas');
        canvas.width = 5 + i;
        canvas.height = 3;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = ['red', 'green', 'blue'][i];
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        return canvas.toDataURL('image/' + ext);
    })""")

    def submit(text, expected, agent="root", kind="feedback"):
        field.fill(text)
        with page.expect_request(URL + "api/chat") as sending:
            if home:
                field.press("Enter")
            else:
                form.locator("button.primary").click()
        payload = sending.value.post_data_json
        assert payload["agent"] == agent and payload["kind"] == kind
        assert payload["text"] == text and payload["images"] == expected
        UUID(payload["client_id"])
        if kind == "goal":
            expect(field).to_have_value(text)
        else:
            expect(page.locator(".mine[data-delivery=sending] img")).to_have_count(
                len(expected)
            )
            expect(field).to_have_value("")
            expect(tray).to_have_count(0)
        assert len(held) == 1
        return held.pop(), payload

    def publish(payload):
        eid = len(events) + 1
        keys = []
        for url in payload["images"]:
            key = f"{len(images) + 1:032x}"
            images[key] = url
            keys.append(key)
        events.insert(
            0,
            {
                "id": eid,
                "ts": 1700000000 + eid,
                "kind": payload["kind"],
                "author": "human",
                "agent": payload["agent"],
                "text": payload["text"],
                "images": keys,
                "client_id": payload["client_id"],
            },
        )
        return eid

    # Reject unsupported attachments before even trying the network.
    form.locator('input[type="file"]').set_input_files(
        {"name": "test.svg", "mimeType": "image/svg+xml", "buffer": b"<svg/>"}
    )
    expect(page.locator("#toast.show")).to_be_visible()
    expect(tray).to_have_count(0)
    assert not held
    with page.expect_file_chooser() as opened:
        picker.click()
    file = {
        "name": "screenshot.png",
        "mimeType": "image/png",
        "buffer": base64.b64decode(png.split(",")[1]),
    }
    opened.value.set_files(file)
    expect(tray).to_have_count(1)
    transfer(field, "paste", jpeg)
    expect(tray).to_have_count(2)
    transfer(field, "drop", webp)
    expect(tray).to_have_count(3)
    # A batch that would take the total above four should preserve the draft.
    form.locator('input[type="file"]').set_input_files([file, file])
    expect(page.locator("#toast")).to_contain_text("4")
    expect(tray).to_have_count(3)
    page.set_viewport_size({"width": 320, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert form.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    form.locator(".remove-image").nth(1).click()
    expect(tray).to_have_count(2)
    if home:
        # A new goal needs a title. It must not borrow the chat draft's images.
        page.click('[data-cmd="compose:goal"]')
        expect(tray).to_have_count(0)
        transfer(field, "drop", jpeg)
        expect(tray).to_have_count(1)
        field.press("Enter")
        assert not held
        post, body = submit("Review chart", [jpeg], kind="goal")
        publish(body)
        post.fulfill(json={"id": 7})
        expect(tray).to_have_count(0)
        page.click('[data-cmd="compose:chat"]')
    else:
        # A second agent has a separate draft. External agents cannot receive images.
        page.click('[data-cmd="chat:b"]')
        expect(tray).to_have_count(0)
        expect(picker).to_be_disabled()
        page.click('[data-cmd="chat:a"]')
        expect(tray).to_have_count(0)
        transfer(field, "paste", jpeg)
        expect(tray).to_have_count(1)
        post, body = submit("For local agent", [jpeg], agent="a")
        post.fulfill(json={"queued": True, "event_id": publish(body)})
        page.click('[data-cmd="chat:root"]')
    expect(tray).to_have_count(2)
    caption = "Compare both" if home else ""
    failed, _ = submit(caption, [png, webp])
    failed.fulfill(status=400, json={"detail": "image_invalid"})
    edit = page.locator('.mine[data-delivery=unconfirmed] [data-cmd^="edit-message:"]')
    field.fill("keep this draft")
    edit.click()
    expect(field).to_have_value("keep this draft")
    field.fill("")
    edit.click()
    expect(field).to_have_value(caption)
    expect(tray).to_have_count(2)
    post, body = submit(caption, [png, webp])
    eid = publish(body)
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(page.locator(".mine[data-delivery]")).to_have_count(0)
    post.fulfill(json={"queued": True, "event_id": eid})
    expected = 3 if home else 2
    expect(sent).to_have_count(expected)
    assert page.evaluate("""!JSON.stringify([sessionStorage, localStorage])
        .includes("data:image/")""")

    # A fresh document must fetch attachment bytes from the protected endpoint.
    reads.clear()
    page.reload()
    if home:
        page.click("#talk-open")
    expect(sent).to_have_count(expected)
    expect(sent.last).to_have_attribute("src", re.compile("^data:image/"))
    sent.last.evaluate("img => img.decode()")
    assert sent.last.evaluate("img => img.naturalWidth === 7")
    last_image = events[0]["images"][-1]
    assert (last_image, "thumbnail=1") in reads and (last_image, "") not in reads
    sent.last.click()
    large = page.locator("dialog .enlarged-image")
    expect(large).to_be_visible()
    large.evaluate("img => img.decode()")
    assert (last_image, "") in reads
    page.keyboard.press("Escape")
    expect(large).not_to_be_visible()
    expect(field).to_be_visible()
    assert not held and not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        for home in (True, False):
            check(browser, home)
        browser.close()
    print("Image upload, drafts, retries, secure previews and reload OK")
