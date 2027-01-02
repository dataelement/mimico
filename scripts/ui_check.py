"""Run against an expendable instance. Never edits a running user's instance."""

import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mimico.api import create
from scripts.accounts_check import bootstrap


class Model:
    model = "本地验收桩"

    def __call__(self, messages, tools):
        return dict(role="assistant", content="已收到反馈")


def run(url, home):
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=shutil.which("chromium"), args=["--no-sandbox"]
        )
        context = b.new_context(locale="zh-CN", viewport={"width": 1360, "height": 900})
        bootstrap(context, url, home)
        errors = []
        context.on("weberror", lambda e: errors.append(str(e.error)))
        context.on(
            "console",
            lambda m: errors.append(m.text[:160]) if m.type == "error" else None,
        )
        context.set_default_timeout(20000)
        pg = context.new_page()
        pg.goto(url)
        menu = pg.locator("#main-menu")
        trigger = pg.locator('[data-cmd="menu"]')

        def click(cmd):
            pg.locator('[data-cmd="' + cmd + '"]:visible').first.click()

        def nav(key):
            if key == "home":
                pg.locator("#bar .brand").click()
            else:
                click("menu")
                menu.locator('a[href="#' + key + '"]').click()
            pg.wait_for_function("key=>document.body.dataset.page===key", arg=key)
            assert not menu.is_visible()

        def submit():
            pg.locator("#editor button.primary").click()
            pg.locator("dialog").wait_for(state="hidden")

        def open_board(link):
            source = pg.url
            href = link.get_attribute("href")
            assert href.startswith("#board/") and href.removeprefix("#board/").isdigit()
            assert link.get_attribute("target") == "_blank"
            assert {"noopener", "noreferrer"} <= set(link.get_attribute("rel").split())
            with context.expect_page() as opened:
                link.click()
            board = opened.value
            frame = board.frame_locator("#dashboard iframe")
            frame.locator("button:enabled").first.wait_for()
            assert board.url == url + "/" + href
            assert board.evaluate("window.opener === null")
            assert pg.url == source and not pg.is_visible("#dashboard")
            assert not board.is_visible("#bar")
            assert board.locator("#dashboard").evaluate("""el => {
                const r = el.getBoundingClientRect();
                return Math.abs(r.x) <= 1 && Math.abs(r.y) <= 1 &&
                    Math.abs(r.width - innerWidth) <= 1 &&
                    Math.abs(r.height - innerHeight) <= 1;
            }""")
            sandbox = board.get_attribute("#dashboard iframe", "sandbox")
            assert sandbox == "allow-scripts"
            board.wait_for_selector("#board-note input")
            return board

        pg.wait_for_selector(".hero")
        assert pg.locator("html").get_attribute("lang") == "en"
        assert not pg.is_visible("#island-chat")
        assert not pg.is_visible("nav") and not pg.is_visible("#progress")
        assert pg.evaluate("document.documentElement.scrollHeight===innerHeight")
        trigger.hover()
        menu.wait_for()
        assert not pg.is_visible("dialog")
        assert trigger.get_attribute("aria-expanded") == "true"
        menu.locator('a[href="#goals"]').click()
        pg.wait_for_selector('body[data-page="goals"] #bar h1')
        assert pg.inner_text("#bar h1") == "Goals"
        assert not menu.is_visible()
        trigger.hover()
        menu.wait_for()
        assert menu.locator('a[aria-current="page"]').get_attribute("href") == "#goals"
        assert menu.locator('a[href="#schedule"]').is_visible()
        pg.locator("#bar .brand").hover()
        menu.wait_for(state="hidden")
        nav("home")
        pg.click("#talk-open")
        pg.fill("#direction", "draft across languages")
        pg.keyboard.press("Control+k")
        menu.wait_for()
        pg.keyboard.press("End")
        assert pg.is_visible('#main-menu a[href="/auth.html"]:focus')
        pg.keyboard.press("ArrowUp")
        assert pg.is_visible('#main-menu a[href="#settings"]:focus')
        pg.keyboard.press("ArrowUp")
        assert pg.is_visible('#main-menu a[href="#tools"]:focus')
        pg.keyboard.press("Escape")
        menu.wait_for(state="hidden")
        assert trigger.evaluate("el => document.activeElement === el")
        assert pg.is_visible("#island-chat")
        assert pg.input_value("#direction") == "draft across languages"
        for code in ("es", "ja", "fr", "zh"):
            click("language")
            pg.locator('dialog [data-cmd="locale:' + code + '"]').click()
            pg.wait_for_selector(
                'html[lang="' + ("zh-CN" if code == "zh" else code) + '"] #island-chat'
            )
            assert pg.is_visible("#island-chat")
            assert pg.input_value("#direction") == "draft across languages"
        pg.reload()
        pg.wait_for_selector('html[lang="zh-CN"] #talk-open')
        pg.click("#talk-open")
        pg.fill("#direction", "你好，Mimico")
        pg.locator("#intention .send").click()
        pg.wait_for_selector('#transcript .mine:has-text("你好，Mimico")')
        pg.wait_for_selector('#transcript .bubble:has-text("已收到反馈")')
        click("compose:goal")
        pg.fill("#direction", "在测试环境里核实目标保存")
        pg.locator("#intention .send").click()
        pg.wait_for_selector('#transcript .bubble:has-text("在测试环境里核实目标保存")')
        pg.keyboard.press("Escape")
        nav("goals")
        pg.wait_for_selector('[data-cmd="goalitem:1"]')
        click("goalitem:1")
        pg.wait_for_selector('dialog pre:has-text("已收到反馈")')
        click("status:1:done")
        pg.wait_for_selector("text=已完成")
        nav("home")
        pg.click("#talk-open")
        pg.fill("#direction", "保留草稿")
        pg.keyboard.press("Escape")
        nav("activity")
        pg.locator("button.watch").first.click()
        pg.wait_for_selector(".player")
        click("seek:1")
        pg.wait_for_selector('#frame p:has-text("已收到反馈")')
        click("seek:-1")
        pg.wait_for_selector('#frame p:has-text("核实目标保存")')
        pg.locator('#frame [data-cmd^="remark:"]').click()
        pg.wait_for_selector("#editor textarea")
        click("close")
        click("exitplay")
        nav("home")
        pg.click("#talk-open")
        assert pg.locator("#direction").input_value() == "保留草稿"
        pg.keyboard.press("Escape")
        nav("settings")
        assert "Template" not in pg.locator("body").inner_text()
        pg.locator("#advanced-settings>summary").click()
        pg.locator("#advanced-settings details>summary").click()
        pg.wait_for_selector("text=主脑使用中")
        nav("examples")
        for idx, key in enumerate(("media", "portfolio", "solar")):
            click("example:" + key)
            card = pg.locator(".appcard").nth(idx)
            board = open_board(card.locator("a.cover"))
            if key == "solar":
                second = open_board(card.locator('a.btn[href^="#board/"]'))
                assert second.url == board.url
                draft = "保留在另一个标签页"
                second.fill("#board-note input", draft)
                board.bring_to_front()
                board.reload()
            frame = board.frame_locator("#dashboard iframe")
            frame.locator("button:enabled").first.wait_for()
            print("dashboard", key, frame.locator("body").inner_text()[:130])
            assert "加载失败" not in frame.locator("body").inner_text()
            if key == "solar":
                assert board.url == second.url
                # Select actual text in the isolated app. Only the explicit
                # quote action may change the feedback draft.
                frame.locator("h1").select_text()
                board.wait_for_selector("[data-cite]")
                assert board.input_value("#board-note input") == ""
                board.locator("[data-cite]").click()
                quote = board.input_value("#board-note input")
                assert "「家庭光储分析」" in quote
                board.fill("#board-note input", quote + "请比较储能方案")
                board.locator("#board-note button.send").click()
                board.wait_for_selector('.updates:has-text("已收到反馈")')
                assert frame.locator("button").first.is_visible()
                assert second.input_value("#board-note input") == draft
                second.close()
            board.close()
            pg.wait_for_selector('body[data-page="examples"]')
        click("workflow:solar")
        pg.locator("#editor button.primary").click()
        pg.wait_for_selector('dialog pre:has-text("推荐 8 kWh")')
        click("close")
        nav("agents")
        click("spawn")
        assert not pg.locator("select[name=template]").is_visible()
        assert not pg.locator("select[name=runtime]").is_visible()
        pg.locator("#editor summary").click()
        assert pg.locator("select[name=template]").input_value() == "default"
        pg.select_option("select[name=runtime]", "codex")
        assert not pg.locator("select[name=template]").is_visible()
        pg.select_option("select[name=runtime]", "native")
        pg.select_option("select[name=template]", "team")
        pg.fill('[name="name"]', "验收员")
        pg.fill('[name="text"]', "检查这次活动")
        submit()
        pg.wait_for_selector("text=验收员")

        def snapshot():
            return pg.request.get(
                url + "/api/state", headers={"X-Mimico": "console"}
            ).json()

        assert snapshot()["agents"][-1]["template"] == "team"
        assert [bool(a["sample"]) for a in snapshot()["agents"]] == [False, True, False]
        assert any(
            e["kind"] == "feedback"
            and "家庭光储分析" in e["text"]
            and "请比较储能方案" in e["text"]
            for e in snapshot()["events"]
        )
        # Only an explicit example goal binds the corresponding version.
        nav("examples")
        click("goal:portfolio")
        pg.wait_for_selector("#editor textarea")
        assert pg.input_value("#editor textarea") == next(
            x["goal"] for x in snapshot()["examples"] if x["id"] == "portfolio"
        )
        pg.fill("#editor textarea", "编辑后再提交")
        submit()
        pg.wait_for_selector('[data-cmd="goalitem:2"]')
        state = snapshot()
        assert state["goals"][0]["title"] == "编辑后再提交"
        assert state["goals"][0]["example_version"] == next(
            v["id"] for v in state["assets"] if v["example_id"] == "portfolio"
        )
        assert state["goals"][1]["example_version"] is None
        nav("brain")
        click("context:root")
        pg.wait_for_selector("text=受保护", state="attached")
        click("close")
        nav("tools")
        click("newtool")
        pg.fill('[name="name"]', "demo")
        pg.fill('[name="title"]', "计算工具")
        submit()
        pg.locator("text=计算工具").first.click()
        pg.locator('button:text-is("试调用")').click()
        pg.locator("#editor button.primary").click()
        pg.wait_for_selector('dialog pre:has-text("42")')
        click("close")
        # A real tool and agent appear on the island. Bundled examples stay out.
        nav("home")
        pg.wait_for_selector(".island .workshop")
        assert pg.locator(".island .companion").count() == 1
        assert pg.locator(".island .observatory").count() == 0
        click("island:all")
        assert "验收员" in pg.inner_text("dialog")
        assert "计算工具" in pg.inner_text("dialog")
        assert "家庭光储分析" not in pg.inner_text("dialog")
        click("close")
        nav("chat")
        pg.fill("#msg textarea", "测试接入")
        pg.locator("#msg button.primary").click()
        pg.wait_for_selector('.mine:has-text("测试接入")')
        for width in (1350, 390):
            pg.set_viewport_size(dict(width=width, height=860))
            for k in [
                "home",
                "goals",
                "schedule",
                "board",
                "brain",
                "agents",
                "tools",
                "log",
                "activity",
                "examples",
                "settings",
                "chat",
            ]:
                pg.goto(url + "/#" + k)
                pg.wait_for_function(
                    "document.body.dataset.page===location.hash.slice(1)"
                )
                assert pg.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth+1"
                ), (width, k)
                assert not pg.is_visible("#bar nav")
                if k != "home":
                    assert pg.is_visible("#bar h1"), (width, k)
                    assert pg.inner_text("#bar h1") == pg.title().split(" · ")[0]
                    assert not pg.is_visible("#view h1"), (width, k)
        nav("home")
        click("statusmenu")
        pg.wait_for_selector('dialog [data-cmd="pause:root"]')
        click("close")
        nav("board")
        board = open_board(pg.locator('.appcard a.btn[href^="#board/"]').first)
        board.close()
        click("buildboard")
        pg.fill("#editor textarea", "展示最近一个月的温度曲线")
        submit()
        pg.wait_for_selector("text=展示最近一个月的温度曲线")
        # Touch users must be able to dismiss the dropdown and reach its last link.
        touch = b.new_page(
            viewport={"width": 320, "height": 480},
            has_touch=True,
            storage_state=context.storage_state(),
        )
        touch.on("pageerror", lambda e: errors.append(str(e)))
        touch.goto(url)
        touch.wait_for_selector("#talk-open")
        touch.tap('[data-cmd="menu"]')
        touch.wait_for_selector("#main-menu")
        assert touch.locator("#main-menu").evaluate("""el => {
            const r = el.getBoundingClientRect();
            return r.left >= 0 && r.right <= innerWidth &&
                r.top >= 0 && r.bottom <= innerHeight;
        }""")
        touch.touchscreen.tap(4, 4)
        touch.wait_for_selector("#main-menu", state="hidden")
        touch.tap('[data-cmd="menu"]')
        touch.tap('#main-menu a[href="#settings"]')
        touch.wait_for_selector('body[data-page="settings"] #bar h1')
        assert not touch.is_visible("#main-menu")
        assert touch.evaluate("document.documentElement.scrollWidth <= innerWidth")
        touch.close()
        b.close()
        assert not errors, errors
        print(
            "Dashboard, tools, chat, goals, agents, context and twelve responsive routes OK"
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(create(home, Model()), port=port, log_level="warning")
        )
        t = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        t.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.1)
            run("http://127.0.0.1:" + str(port), home)
        finally:
            server.should_exit = True
            t.join(8)
