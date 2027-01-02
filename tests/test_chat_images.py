"""Exercise the console, storage and both model transports with no paid calls."""

import base64
import io
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import httpx
from console_client import admin_client
from PIL import Image

from mimico import chat_images
from mimico.api import create
from mimico.llm import ChatModel
from mimico.store import Store


def picture(fmt="PNG", size=(36, 20), color="green", **kwargs):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, fmt, **kwargs)
    return f"data:{Image.MIME[fmt]};base64," + base64.b64encode(out.getvalue()).decode()


class Images(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.requests = []
        self.model = ChatModel(
            "vision",
            base_url="https://example.invalid/v1",
            api_key="test",
            transport=httpx.MockTransport(self.respond),
        )
        self.open_console("mimico")

    def respond(self, request):
        self.requests.append(json.loads(request.content)["messages"])
        msg = {"role": "assistant", "content": "received"}
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": msg}]}
        )

    def open_console(self, profile):
        app = create(self.home / profile, self.model, profile=profile)
        self.engine = app.state.engine
        self.store = self.engine.s
        self.addCleanup(self.engine.close)
        # No automatic scheduler. We explicitly run the cycles under test.
        self.client = admin_client(app, headers={"X-Mimico": "console"})
        self.addCleanup(self.client.close)

    def post(self, **fields):
        payload = {
            "kind": "feedback",
            "client_id": uuid.uuid4().hex,
            "images": [picture()],
        }
        return self.client.post("/api/chat", json={**payload, **fields})

    def test_private_image_history_and_restart(self):
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "private description"
        image = picture("JPEG", (600, 200), exif=exif)
        cid = uuid.uuid4().hex
        response = self.post(client_id=cid, images=[image, picture("WEBP")])
        self.assertEqual(response.status_code, 200, response.text)
        eid = response.json()["event_id"]
        state = self.client.get("/api/state").json()
        event = state["events"][0]
        self.assertEqual(event["id"], eid)
        self.assertEqual(event["text"], "")
        self.assertEqual(event["client_id"], cid)
        self.assertEqual(len(event["images"]), 2)
        self.assertNotIn("base64", json.dumps(state))
        self.assertEqual(
            self.client.get(f"/api/events?before={eid + 1}").json()[0], event
        )
        path = "/api/images/" + event["images"][0]
        for headers in ({"X-Mimico": ""}, {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.client.get(path, headers=headers).status_code, 403)
        response = self.client.get(path)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["content-type"], "image/jpeg")
        with Image.open(io.BytesIO(response.content)) as pic:
            self.assertFalse(pic.getexif())
            self.assertEqual(pic.size, (200, 600))
        thumb = self.client.get(path + "?thumbnail=1")
        with Image.open(io.BytesIO(thumb.content)) as pic:
            self.assertEqual(pic.format, "WEBP")
            self.assertLessEqual(max(pic.size), 288)
        reopened = Store(self.store.home)
        self.assertEqual(
            reopened.one("SELECT body FROM chat_images WHERE id=?", event["images"][0])[
                "body"
            ],
            response.content,
        )
        self.assertEqual(self.client.get("/api/images/missing").status_code, 404)

    def test_goal_pause_resume_and_duplicate(self):
        cid = uuid.uuid4().hex
        result = self.post(
            kind="goal", text="Compare", client_id=cid, images=[picture(), picture()]
        )
        gid = result.json()["id"]
        event = self.client.get("/api/state").json()["events"][0]
        self.assertEqual(event["author"], "human")
        self.assertEqual(
            self.post(kind="goal", text="Compare", client_id=cid).json()["detail"],
            "image_conflict",
        )
        self.assertEqual(len(self.store.all("SELECT id FROM goals")), 1)
        self.engine.goal(id=gid, status="paused")
        self.assertIsNone(self.store.one("SELECT images FROM inbox")["images"])
        self.engine.goal(id=gid, status="active")
        _, events = self.engine._claim("root")
        self.assertEqual(len(events), 1)
        self.assertEqual(json.loads(events[0]["images"]), event["images"])
        self.assertNotIn("base64", chat_images.input_text(events[0]))

    def test_validation_limits_and_atomic_write(self):
        image = picture()
        animated = picture(
            "PNG", save_all=True, append_images=[Image.new("RGB", (36, 20))]
        )
        for urls in (
            [],
            [image] * 5,
            ["https://example.invalid/photo.png"],
            [animated],
            [image, "data:image/jpeg;base64,PHN2Zy8+"],
            [image.replace("png", "webp")],
        ):
            res = self.post(images=urls)
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.json(), {"detail": "image_invalid"})
        self.assertEqual(
            self.post(kind="goal", text=" ").json()["detail"], "image_missing_text"
        )
        self.assertEqual(
            self.post(images=[picture(size=(16385, 1))]).json()["detail"],
            "image_dimensions",
        )
        with patch.object(chat_images, "PER_IMAGE", 18):
            self.assertEqual(self.post().json()["detail"], "image_limit")
        with patch.object(
            chat_images, "TOTAL", len(base64.b64decode(image.split(",")[1]))
        ):
            self.assertEqual(
                self.post(images=[image, image]).json()["detail"], "image_limit"
            )
        with patch.object(chat_images, "MAX_REQUEST", 20):
            self.assertEqual(self.post().status_code, 413)
            self.assertEqual(
                self.client.post(
                    "/api/chat", content=iter([b"x" * 12] * 2)
                ).status_code,
                413,
            )
        self.assertEqual(
            self.client.post("/api/action/send", content=b"x" * 600001).status_code, 413
        )
        self.store.execute("UPDATE agents SET status='stopped' WHERE id='root'")
        self.assertEqual(self.post().status_code, 400)
        self.assertFalse(self.store.all("SELECT id FROM chat_images"))
        self.assertFalse(self.store.all("SELECT id FROM inbox"))

    def test_pending_uploads_keep_all_accepted_pictures_in_order(self):
        self.post(images=[picture()] * 3).raise_for_status()
        self.assertEqual(
            self.post(images=[picture()] * 2).json()["detail"], "image_pending"
        )
        self.post(images=[picture("JPEG")]).raise_for_status()
        self.assertEqual(len(self.store.all("SELECT id FROM chat_images")), 4)
        _, events = self.engine._claim("root")
        text = " ".join(map(chat_images.input_text, events))
        messages = [{"role": "user", "content": text}]
        content = chat_images.model_messages(self.store, "root", messages, self.model)[
            0
        ]["content"]
        self.assertEqual(len(content), 5)
        self.assertTrue(content[-1]["image_url"]["url"].startswith("data:image/jpeg;"))

    def test_unsupported_destinations(self):
        self.engine.model = None
        self.assertEqual(self.post().json()["detail"], "image_model_required")
        self.engine.model = self.model
        with patch.object(self.model, "modalities", ()):
            self.assertEqual(self.post().json()["detail"], "image_unsupported")
        self.store.execute("UPDATE agents SET runtime='codex' WHERE id='root'")
        self.assertEqual(self.post().json()["detail"], "image_unsupported")
        self.assertFalse(self.store.all("SELECT id FROM chat_images"))

    def test_scoped_transient_expansion(self):
        self.post(text="Look", images=[picture(), picture("JPEG")]).raise_for_status()
        marker = chat_images.input_text(self.store.one("SELECT * FROM inbox"))
        msgs = [
            {"role": role, "content": marker}
            for role in ("system", "assistant", "tool")
        ]
        msgs.append({"role": "user", "content": [{"type": "text", "text": marker}]})
        original = json.dumps(msgs)

        def expand(aid):
            return chat_images.model_messages(self.store, aid, msgs, self.model)

        self.assertEqual(expand("other"), msgs)
        processed = expand("root")
        self.assertEqual(processed, expand("root"))
        self.assertEqual(msgs[:3], processed[:3])
        self.assertEqual(json.dumps(msgs), original)
        blocks = processed[-1]["content"]
        self.assertEqual(blocks[0]["text"], "Look\n[image] [image]")
        self.assertTrue(
            blocks[1]["image_url"]["url"].startswith("data:image/png;base64,")
        )
        self.assertTrue(
            blocks[2]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        )
        msgs.extend([{"role": "user", "content": "later"}] * 2)
        self.assertNotIn("base64", json.dumps(expand("root")))

    def assert_model_received_image(self):
        row = self.store.agent("root")
        self.assertEqual(row["status"], "idle", row["result"])
        self.assertTrue(self.requests)
        urls = [
            p["image_url"]["url"]
            for m in self.requests[0]
            if isinstance(m.get("content"), list)
            for p in m["content"]
            if p["type"] == "image_url"
        ]
        self.assertEqual(len(urls), 1)
        self.assertNotIn("mimico-image:", json.dumps(self.requests[0]))
        with Image.open(io.BytesIO(base64.b64decode(urls[0].split(",")[1]))) as image:
            self.assertEqual(image.getpixel((1, 1)), (0, 128, 0))
        self.assertNotIn("base64,", row["checkpoint"] or "")
        self.assertNotIn("base64,", json.dumps(self.store.all("SELECT * FROM events")))

    def test_native_actual_transport(self):
        self.open_console("native")
        self.post().raise_for_status()
        actions = [{"action": "model"}, {"action": "rest", "text": "ok"}]
        with patch.object(self.engine.assets, "invoke", side_effect=actions):
            self.engine.cycle("root")
        self.assert_model_received_image()

    @unittest.skipUnless(
        os.getenv("MIMICO_TEST_DSH") == "1", "requires local SDK image"
    )
    def test_dsh_actual_transport(self):
        self.post(text="Check the attached picture").raise_for_status()
        with patch.object(self.engine, "public_web", False):
            self.engine.cycle("root")
        self.assert_model_received_image()
        for path in (self.store.home / "agents" / "root").rglob("*.json*"):
            self.assertNotIn(b"data:image/png;base64,", path.read_bytes())
