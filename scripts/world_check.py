"""Offline UI regression for the island. All requests are fulfilled in memory."""

import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"


def sample(count=0):
    agents = [
        {"id": "root", "name": "Mimico", "parent": None, "status": "idle"},
        {"id": "demo", "name": "示例", "parent": "root", "status": "idle", "sample": 1},
        {"id": "old", "name": "已停止", "parent": "root", "status": "stopped"},
    ]
    assets = [
        {
            "id": 1,
            "name": "demo-solar",
            "example_id": "solar",
            "title": "示例",
            "kind": "app",
            "active": 1,
            "owner": "root",
        },
        {
            "id": 2,
            "name": "runtime-root",
            "title": "运行程序",
            "kind": "runtime",
            "active": 1,
        },
    ]
    for index in range(count):
        agents.append(
            {
                "id": f"a{index}",
                "parent": "root",
                "name": f"伙伴 {index}",
                "sample": 0,
                "status": "running" if index == 1 else "idle",
                "runtime": "native",
                "task": "核实用电量",
                "result": "",
                "turns": 0,
                "wakes": 1,
            }
        )
    if count:
        assets.extend(
            [
                {
                    "id": 3,
                    "kind": "app",
                    "name": "solar",
                    "title": "自建看板",
                    "active": 1,
                    "owner": "root",
                },
                {
                    "id": 4,
                    "kind": "tool",
                    "name": "sum",
                    "title": "汇总",
                    "active": 0,
                    "owner": "root",
                },
                {
                    "id": 5,
                    "kind": "tool",
                    "name": "sum",
                    "title": "汇总二版",
                    "active": 1,
                    "owner": "root",
                },
            ]
        )
    return {
        "agents": agents,
        "assets": assets,
        "grants": [],
        "examples": [{"id": "solar"}],
        "goals": [],
        "events": [
            {"ts": 2, "agent": "root", "id": 2, "kind": "answer", "text": "已完成"},
            {"ts": 1, "agent": "root", "id": 1, "kind": "wake", "text": "核实用电量"},
        ],
        "environment": [{"name": "meter", "description": "本地电表读数"}]
        if count
        else [],
        "model": "local",
        "templates": {"default": {"agents": True}},
    }


def check():
    data, errors = sample(), []

    def handle(request):
        url = urlsplit(request.request.url)
        if url.netloc == "island.invalid" and request.request.method == "GET":
            if url.path == "/api/state":
                return request.fulfill(json=data)
            if url.path.startswith("/api/version/"):
                version = int(url.path.split("/")[-1])
                asset = next(
                    asset for asset in data["assets"] if asset["id"] == version
                )
                return request.fulfill(
                    json=dict(asset, code="print(42)", html="<p>看板内容</p>")
                )
            root, file = WEB, url.path[1:] or "index.html"
            if file.startswith("examples/ui/"):
                root, file = WEB.parent / "examples/ui", file.removeprefix("examples/ui/")
            path = (root / file).resolve()
            if path.is_relative_to(root) and path.is_file():
                return request.fulfill(path=path)
        errors.append(url.path)
        request.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium"), headless=True
        )
        context = browser.new_context(locale="zh-CN", reduced_motion="reduce")
        context.set_default_timeout(15000)
        context.on("weberror", lambda e: errors.append(str(e.error)))
        context.route("**/*", handle)
        context.add_init_script(
            "if(window===top && location.origin==='https://island.invalid')"
            "localStorage.setItem('mimico.language','zh')"
        )
        page = context.new_page()
        page.goto("https://island.invalid/")
        page.wait_for_selector(".waypost")
        assert page.locator(".island-marker").count() == 1
        page.click(".waypost")
        assert "创建智能体" in page.inner_text("dialog")
        page.keyboard.press("Escape")
        data["contact"] = {
            "id": 3,
            "ts": 3,
            "agent": "root",
            "text": "Need input <strong>!",
        }
        data["expression"] = {
            "id": 4,
            "text": "One moment",
            "frames": ["abc" * 12, "f0f" * 12],
        }
        page.wait_for_selector("#talk-open.has-message")
        page.wait_for_selector("#expression canvas")
        assert "One moment" in page.inner_text("#expression")
        page.click("#talk-open")
        assert page.inner_text("#transcript").count("Need input <strong>!") == 1
        assert not page.locator("#talk-open").evaluate(
            "el=>el.classList.contains('has-message')"
        )
        page.fill("#direction", "正在输入的目标")
        data = sample(1)
        data["agents"][0].update(status="sleeping", due=1800000300, reason="检查进度")
        data["agents"][-1].update(status="sleeping", due=1800000200, reason="核对 <b> 读数")
        page.wait_for_selector(".companion")
        assert not page.is_visible("#expression")
        assert page.input_value("#direction") == "正在输入的目标"
        assert page.locator(".island-marker").count() == 4
        # Inspect the real queue during a chat without sending the draft or a wake.
        preview = page.locator(".plan-preview")
        assert "核对 <b> 读数" in preview.inner_text()
        preview.click()
        plan = page.locator("#live-plan")
        assert plan.locator("li p").all_text_contents() == ["核对 <b> 读数", "检查进度"]
        assert plan.locator("li b").count() == 0
        data["agents"][-1].update(due=1800000500, reason="延后核对")
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        plan.get_by_text("延后核对").wait_for()
        assert plan.locator("li p").all_text_contents() == ["检查进度", "延后核对"]
        page.keyboard.press("Escape")
        assert page.input_value("#direction") == "正在输入的目标"
        assert "检查进度" in preview.inner_text()
        data["agents"][-1].update(status="paused")
        data["agents"][0].update(status="running", ts=4, due=None)
        data["events"].insert(
            0, dict(id=6, ts=6, agent="root", kind="call", text="bash")
        )
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        page.wait_for_selector('.plan-preview:has-text("运行命令")')
        assert "检查进度" not in preview.inner_text()
        preview.click()
        assert plan.locator("ol.suspended li p").inner_text() == "延后核对"
        assert "暂无定时计划" in plan.inner_text()
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
        page.click(".companion")
        assert "核实用电量" in page.inner_text("dialog")
        page.keyboard.press("Escape")
        data = sample(12)
        for width in (1360, 820, 761, 640, 390, 320, 1920):
            page.set_viewport_size({"width": width, "height": 900})
            page.reload()
            page.wait_for_selector(".island-count")
            assert page.locator(".companion").count() == 3
            assert page.evaluate("document.documentElement.scrollWidth") == width
            page.evaluate("document.fonts.ready")
            assert page.evaluate("""() => [...document.querySelectorAll(
              '.island-marker,#talk-open,.spirit,#island-status')].every(el => {
                const r=el.getBoundingClientRect();
                return el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
              })"""), width
        page.set_viewport_size({"width": 350, "height": 900})
        page.click(".workshop")
        assert "当前 v5 · 共 2 个版本" in page.inner_text("dialog")
        page.click(".island-external summary")
        assert "本地电表读数" in page.inner_text("dialog")
        page.click('.island-entry[data-cmd="version:5"]')
        page.wait_for_selector('dialog pre:text("print(42)")')
        page.keyboard.press("Escape")
        page.click(".observatory")
        source = page.url
        link = page.locator('dialog a.island-entry[href="#board/3"]')
        assert link.get_attribute("target") == "_blank"
        assert {"noopener", "noreferrer"} <= set(link.get_attribute("rel").split())
        with context.expect_page() as opened:
            link.click()
        board = opened.value
        board.set_viewport_size({"width": 350, "height": 900})
        board.frame_locator("#dashboard iframe").get_by_text("看板内容").wait_for()
        assert board.url == "https://island.invalid/#board/3"
        assert board.evaluate("window.opener === null")
        assert not board.is_visible("#bar")
        assert board.is_visible("#board-note input")
        assert board.evaluate("""() => {
            const root = document.documentElement;
            return root.scrollWidth === innerWidth && root.scrollHeight === innerHeight;
        }""")
        assert page.url == source and link.is_visible()
        # An update offers a separate tab, leaving the current version and draft intact.
        board.fill("#board-note input", "旧版反馈")
        previous = next(a for a in data["assets"] if a["id"] == 3)
        previous["active"] = 0
        data["assets"].append(dict(previous, id=6, active=1, title="新版看板"))
        newer = board.locator('.updates a[href="#board/6"]')
        with context.expect_page() as updated:
            newer.click()
        latest = updated.value
        latest.frame_locator("iframe").get_by_text("看板内容").wait_for()
        assert latest.title() == "新版看板 · Mimico"
        assert board.input_value("#board-note input") == "旧版反馈"
        latest.locator('#board-note a[href="#board"]').click()
        latest.wait_for_selector('#bar:not([hidden])')
        assert latest.url.endswith("#board")
        latest.close()
        board.reload()
        board.wait_for_selector('#dashboard .empty a[href="#board/6"]')
        assert board.locator("iframe").count() == 0
        board.close()
        page.wait_for_selector('dialog a.island-entry[href="#board/6"]')
        page.keyboard.press("Escape")
        page.click('.island-marker[data-cmd="island:agents"]')
        assert page.locator("dialog .island-entry").count() == 12
        page.keyboard.press("Escape")
        page.goto("https://island.invalid/#activity")
        page.click(".watch")
        page.click('[data-cmd="seek:1"]')
        assert "已完成" in page.inner_text("#frame p")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    check()
    print("Island UI checks passed")
