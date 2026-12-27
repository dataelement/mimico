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


class Model:
    model = "本地验收桩"

    def __call__(self, messages, tools):
        return dict(role="assistant", content="已收到反馈")


def run(url):
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=shutil.which("chromium"), args=["--no-sandbox"]
        )
        pg = b.new_page(locale="zh-CN", viewport={"width": 1360, "height": 900})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on(
            "console",
            lambda m: errors.append(m.text[:160]) if m.type == "error" else None,
        )
        pg.set_default_timeout(20000)
        pg.goto(url)

        def click(cmd):
            pg.locator('[data-cmd="' + cmd + '"]:visible').first.click()

        def nav(key):
            pg.locator('aside a[href="#' + key + '"]').click()

        def submit():
            pg.locator("#editor button.primary").click()
            pg.locator("dialog").wait_for(state="hidden")

        pg.wait_for_selector(".hero")
        click("goal")
        pg.fill("#editor textarea", "在测试环境里核实目标保存")
        submit()
        pg.wait_for_selector('[data-cmd="goalitem:1"]')
        click("goalitem:1")
        pg.wait_for_selector('dialog pre:has-text("已收到反馈")')
        click("status:1:done")
        pg.wait_for_selector("text=已完成")
        nav("examples")
        for idx, key in enumerate(("media", "portfolio", "solar")):
            click("example:" + key)
            pg.wait_for_selector('[data-cmd^="open:"]')
            pg.locator(".appcard").nth(idx).locator('[data-cmd^="open:"]').click()
            frame = pg.frame_locator("iframe")
            frame.locator("button").first.wait_for()
            pg.wait_for_function("!!document.querySelector('iframe')")
            pg.wait_for_timeout(750)
            print("dashboard", key, frame.locator("body").inner_text()[:130])
            assert "加载失败" not in frame.locator("body").inner_text()
            click("close")
        click("workflow:solar")
        submit()
        pg.locator('div.row:has-text("家庭光储分析 · 示例")').first.click()
        pg.wait_for_selector('dialog pre:has-text("推荐 8 kWh")')
        click("close")
        nav("agents")
        click("spawn")
        pg.fill('[name="name"]', "验收员")
        pg.fill('[name="text"]', "检查这次活动")
        submit()
        pg.wait_for_selector("text=验收员")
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
        nav("chat")
        pg.fill("#msg textarea", "测试接入")
        pg.locator("#msg button").click()
        pg.wait_for_selector('.mine:has-text("测试接入")')
        for width in (1350, 390):
            pg.set_viewport_size(dict(width=width, height=860))
            for k in [
                "home",
                "goals",
                "board",
                "brain",
                "agents",
                "tools",
                "log",
                "examples",
                "settings",
                "chat",
            ]:
                pg.goto(url + "/#" + k)
                pg.wait_for_function(
                    "document.querySelector('nav a.active,.footlink.active')?.hash===location.hash"
                )
                assert pg.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth+1"
                ), (width, k)
        b.close()
        assert not errors, errors
        print(
            "Dashboard, tools, chat, goals, agents, context and ten responsive routes OK"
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
            run("http://127.0.0.1:" + str(port))
        finally:
            server.should_exit = True
            t.join(8)
