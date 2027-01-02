"""Play the optional challenge with a scripted model and real sandboxed agent."""

import json
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

import httpx
from console_client import admin_client

from integrations.welcome import MAX_ATTEMPTS, matches, public_strategy, register
from mimico import sandbox
from mimico.api import create
from mimico.llm import ChatModel


def guess(word, **extra):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "type": "function",
                "id": "call_" + word,
                "function": {
                    "name": "ext_guess",
                    "arguments": json.dumps({"guess": word, **extra}),
                },
            }
        ],
    }


class Model:
    model = "offline"
    closed = False

    def __init__(self):
        self.steps = []
        self.inputs = []

    def __call__(self, messages, tools):
        self.inputs.append((messages, tools))
        step = self.steps.pop(0)
        return step() if callable(step) else step

    def close(self):
        self.closed = True


class Matches(unittest.TestCase):
    def test_misplaced_and_absent_letters_give_identical_feedback(self):
        self.assertEqual(matches("Anna", "NAAN"), [False] * 4)
        self.assertEqual(matches("Anna", "NAAN"), matches("Anna", "QXZJ"))
        self.assertEqual(matches("Anna", "ALAN"), matches("Anna", "AQXZ"))

    def test_repeats_checked_independently_ignoring_case(self):
        self.assertEqual(matches("Anna", "aaaa"), [True, False, False, True])
        self.assertEqual(matches("Anna", "NNNA"), [False, True, True, True])
        self.assertEqual(matches("Anna", "aNNa"), [True] * 4)

    def test_only_short_plain_text_can_be_a_public_caption(self):
        self.assertEqual(public_strategy("  保留猜对的位置。 "), "保留猜对的位置。")
        self.assertEqual(public_strategy("A" * 140), "A" * 140)
        for unsafe in (
            None,
            {},
            " ",
            "X" * 141,
            "A\nB",
            "B\u202eC",
            "<analysis>private</analysis>",
            "[think]private",
            "<img src=x>",
            "Bearer " + "x" * 20,
        ):
            with self.subTest(unsafe=unsafe):
                self.assertEqual(public_strategy(unsafe), "")


@unittest.skipUnless(sandbox.available(), "requires Linux bwrap sandbox")
class Welcome(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, MIMICO_TURNS="12", MIMICO_HARNESS="0")
        env.start()
        self.addCleanup(env.stop)
        self.model = Model()
        self.app = create(tmp.name, self.model, extensions=[register])
        self.engine = self.app.state.engine
        self.addCleanup(self.engine.close)
        self.client = admin_client(self.app, headers={"X-Mimico": "console"})
        self.addCleanup(self.client.close)
        self.addCleanup(self.post, "stop")
        self.assertEqual(self.app.state.start_page, "/welcome.html")

    def get(self):
        result = self.client.get("/api/welcome")
        result.raise_for_status()
        return result.json()

    def post(self, action, status=200, **body):
        response = self.client.post("/api/welcome/" + action, json=body)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def wait(self, status):
        end = time.monotonic() + 30
        while time.monotonic() < end:
            snapshot = self.get()
            if snapshot["status"] != "running":
                self.assertEqual(snapshot["status"], status, snapshot)
                return snapshot
            time.sleep(0.04)
        self.fail(f"Timed out waiting for {status}")

    def test_isolation_and_resume(self):
        self.assertEqual(
            self.get(),
            {
                "model": "offline",
                "status": "ready",
                "length": 0,
                "max_attempts": MAX_ATTEMPTS,
                "attempts": [],
            },
        )
        goal = "Guess my English name in as few attempts as possible."
        self.model.steps = [
            guess("NOTVALID"),
            guess("alan"),
            {
                "role": "assistant",
                "content": "Trying again?",
                "reasoning_content": "private",
            },
            guess("ANNA"),
        ]
        before = self.engine.s.all("SELECT * FROM events")
        first = self.post("start", name="AnNa", goal=goal)
        self.assertEqual(
            first,
            {
                "model": "offline",
                "game_model": "offline",
                "status": "running",
                "length": 4,
                "max_attempts": MAX_ATTEMPTS,
                "attempts": [],
            },
        )
        waiting = self.wait("waiting")
        self.assertNotIn("answer", waiting)
        self.assertEqual(waiting["reply"], "Trying again?")
        self.assertNotIn("private", json.dumps(waiting))
        expected = {
            "guess": "ALAN",
            "matches": [True, False, False, False],
            "confirmed": "A___",
        }
        self.assertEqual(waiting["attempts"], [expected])
        self.assertTrue(all(type(x) is bool for x in waiting["attempts"][0]["matches"]))
        self.post("start", 409, name="Test", goal=goal)
        self.assertEqual(self.post("continue")["status"], "running")
        won = self.wait("won")
        self.assertEqual(won["answer"], "AnNa")
        self.assertEqual(
            won["attempts"],
            [expected, {"guess": "ANNA", "matches": [True] * 4, "confirmed": "ANNA"}],
        )
        self.assertNotIn("reply", won)
        self.assertEqual(len(self.model.inputs), 4)
        for messages, tools in self.model.inputs:
            self.assertNotIn("anna", json.dumps([messages, tools]).lower())
            self.assertIn(goal, json.dumps(messages))
            self.assertIn("Name length 4", json.dumps(tools))
        last = self.model.inputs[-1][0]
        receipts = [json.loads(m["content"]) for m in last if m["role"] == "tool"]
        self.assertIn("error", receipts[0])
        self.assertEqual(
            receipts[1], dict(**expected, won=False, remaining=MAX_ATTEMPTS - 1)
        )
        self.assertFalse(self.model.closed)
        self.assertEqual(self.engine.s.all("SELECT * FROM events"), before)
        self.assertEqual(self.engine.s.all("SELECT * FROM goals"), [])
        self.assertNotIn("guess", self.engine.assets.external)
        self.post("continue", 409)

    def test_caption_is_live_and_separate_from_the_judge_and_private_output(self):
        entered, release = Event(), Event()

        def in_flight():
            entered.set()
            release.wait(20)
            return guess("ANNA", strategy="<think>private</think>")

        self.addCleanup(release.set)
        self.model.steps = [
            {**guess("ALAN", strategy="  First try  "), "reasoning_content": "private"},
            in_flight,
        ]
        self.post("start", name="Anna", goal="Guess")
        self.assertTrue(entered.wait(15))
        try:
            # A main model switch must not relabel this trial.
            self.engine.model = Model()
            self.engine.model.model = "new-model"
            live = self.get()
            self.assertEqual(live["status"], "running")
            self.assertEqual(live["model"], "new-model")
            self.assertEqual(live["game_model"], "offline")
            self.assertNotIn("answer", live)
            self.assertNotIn("private", json.dumps(live))
            row = {
                "guess": "ALAN",
                "matches": [True, False, False, False],
                "confirmed": "A___",
            }
            self.assertEqual(live["attempts"], [{**row, "strategy": "First try"}])
            messages, tools = self.model.inputs[-1]
            params = next(
                t["function"]["parameters"]
                for t in tools
                if t["function"]["name"] == "ext_guess"
            )
            self.assertEqual(params["required"], ["guess"])
            self.assertEqual(params["properties"]["strategy"]["maxLength"], 140)
            receipts = [
                json.loads(m["content"]) for m in messages if m["role"] == "tool"
            ]
            self.assertEqual(
                receipts, [dict(**row, won=False, remaining=MAX_ATTEMPTS - 1)]
            )
        finally:
            release.set()
        won = self.wait("won")
        self.assertEqual(won["game_model"], "offline")
        self.assertEqual(
            won["attempts"][1],
            {"guess": "ANNA", "matches": [True] * 4, "confirmed": "ANNA"},
        )
        self.assertNotIn("private", json.dumps(won))

    def test_model_receives_confirmed_letters_after_later_misses(self):
        # Inspect serialized Chat Completions requests, not just the UI snapshot.
        sequence = ["JOE", "IDA", "LEO", "ABE", "AVA", "BOB"]
        history = []

        def provider(request):
            messages = json.loads(request.read())["messages"]
            turn = len(history)
            history.append(
                [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
            )
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "tool_calls",
                            "message": guess(sequence[turn]),
                        }
                    ]
                },
            )

        self.engine.model = ChatModel(
            "trial",
            api_key="offline",
            base_url="https://model.invalid/v1",
            transport=httpx.MockTransport(provider),
        )
        self.post("start", name="Bob", goal="Guess my name.")
        rows = self.wait("won")["attempts"]
        self.assertEqual(len(history), len(sequence))
        self.assertEqual(rows[0]["matches"], [False, True, False])
        self.assertEqual(rows[-1]["confirmed"], "BOB")
        for turn, reports in enumerate(history):
            self.assertEqual(len(reports), turn)
            if turn:
                last = reports[-1]
                self.assertEqual(last["guess"], sequence[turn - 1])
                self.assertEqual(last["confirmed"], "_O_")
                self.assertEqual(rows[turn - 1]["confirmed"], last["confirmed"])
                self.assertEqual(last["matches"], [False, turn == 1, False])

    def test_input_limits_and_unconfigured_model(self):
        for name in ("", "Amy1", "Åsa", "Ana ", "X" * 19, "A\n", None):
            self.post("start", 400, name=name, goal="Guess")
        for invalid in ("xx", "en\nignore", ["zh"], None):
            self.post("start", 400, name="Amy", goal="Guess", language=invalid)
        self.post("start", 400, name="A", goal="  ")
        self.post("continue", 409)
        self.engine.model = None
        self.assertIsNone(self.get()["model"])
        self.post("start", 409, name="A", goal="Guess")
        self.assertEqual(self.get()["status"], "ready")
        self.assertEqual(self.model.inputs, [])

    def test_player_language_applies_to_new_moves_without_rewriting_the_goal(self):
        goal = "My own goal.  Keep this text exactly!"
        pause = {"role": "assistant", "content": "…"}
        self.model.steps = [
            guess("CAL", strategy="从常见组合开始。"),
            pause,
            pause,
            guess("ANA", strategy="別の組み合わせ。"),
        ]
        self.post("start", name="Ana", goal=goal, language="zh")
        first = self.wait("waiting")
        self.post("continue", 400, language={"injected": True})
        self.assertEqual(self.get(), first)
        self.client.post("/api/welcome/continue").raise_for_status()
        self.wait("waiting")
        self.post("continue", language="ja")
        result = self.wait("won")
        self.assertEqual(result["attempts"][0], first["attempts"][0])
        self.assertEqual(result["attempts"][1]["strategy"], "別の組み合わせ。")
        for (messages, tools), language in zip(
            self.model.inputs, ["Simplified Chinese"] * 3 + ["Japanese"], strict=True
        ):
            desc = next(
                t["function"]["description"]
                for t in tools
                if t["function"]["name"] == "ext_guess"
            )
            self.assertIn("captions and replies to the player in " + language, desc)
            wake = next(
                m["content"]
                for m in reversed(messages)
                if m["role"] == "user" and m["content"].startswith("WAKE ")
            )
            self.assertEqual(json.loads(wake[5:])["active_goals"][0]["title"], goal)

    def test_full_allowance_across_wakes_then_fresh_round(self):
        self.assertEqual(MAX_ATTEMPTS, 26)
        self.model.steps = [guess("Z") for _ in range(MAX_ATTEMPTS)] + [guess("A" * 18)]
        self.post("start", name="A", goal="Guess")
        for n in (12, 24):
            paused = self.wait("waiting")
            self.assertEqual(len(paused["attempts"]), n)
            self.assertNotIn("answer", paused)
            self.assertEqual(self.post("continue")["status"], "running")
        result = self.wait("limit")
        self.assertNotIn("answer", result)
        self.assertEqual(len(result["attempts"]), MAX_ATTEMPTS)
        self.assertEqual(len(self.model.inputs), MAX_ATTEMPTS)
        self.post("continue", 409)
        self.post("start", name="a" * 18, goal="Guess again")
        self.assertEqual(self.wait("won")["answer"], "a" * 18)
        self.assertFalse(self.model.closed)
        self.assertEqual(self.model.steps, [])

    def test_nonwords_and_win_on_final_guess(self):
        with patch("integrations.welcome.MAX_ATTEMPTS", 2):
            self.model.steps = [guess("XJJX"), guess("jXXj")]
            self.post("start", name="JxxJ", goal="Guess")
            result = self.wait("won")
        self.assertEqual(result["max_attempts"], 2)
        self.assertEqual(
            result["attempts"],
            [
                {"guess": "XJJX", "matches": [False] * 4, "confirmed": "____"},
                {"guess": "JXXJ", "matches": [True] * 4, "confirmed": "JXXJ"},
            ],
        )

    def test_interrupted_model_cannot_publish_a_late_guess(self):
        entered, release, finished = Event(), Event(), Event()

        def in_flight():
            entered.set()
            release.wait(20)
            finished.set()
            return guess("BETTY")

        self.addCleanup(release.set)
        self.model.steps = [in_flight, guess("BOB")]
        self.post("start", name="Betty", goal="Guess")
        self.assertTrue(entered.wait(15))
        self.post("start", 409, name="Bob", goal="Guess")
        stopped = self.post("stop")
        self.assertEqual(stopped["status"], "stopped")
        self.assertNotIn("answer", stopped)
        self.assertEqual(stopped["attempts"], [])
        self.post("continue", 409)
        # Repeatedly stopping and restarting does not occupy the host pool or
        # cause queued games to consume tokens after they have been stopped.
        with patch.object(self.engine.pool, "submit", side_effect=AssertionError):
            for _ in range(4):
                self.post("start", name="Max", goal="Guess")
                self.post("stop")
            self.post("start", name="Bob", goal="Guess")
        self.assertEqual(len(self.model.inputs), 1)
        release.set()
        self.assertTrue(finished.wait(5))
        result = self.wait("won")
        self.assertEqual(result["answer"], "Bob")
        self.assertEqual(len(result["attempts"]), 1)
        self.assertFalse(self.model.closed)

    def test_private_output_and_errors_are_not_published(self):
        def fail():
            raise RuntimeError("provider details are private")

        self.model.steps = [
            {"role": "assistant", "content": "<think>private</think>"},
            fail,
        ]
        self.post("start", name="Eve", goal="Guess")
        self.assertNotIn("reply", self.wait("waiting"))
        self.assertEqual(self.post("stop")["status"], "stopped")
        self.post("start", name="Eve", goal="Guess")
        result = self.wait("error")
        self.assertNotIn("answer", result)
        self.assertNotIn("reply", result)
        self.assertNotIn("private", json.dumps(result))

    def test_shutdown_cleans_waiting_game(self):
        self.model.steps = [{"role": "assistant", "content": "Ready later."}]
        homes = []

        def directory(**options):
            home = TemporaryDirectory(**options)
            homes.append(Path(home.name))
            return home

        with patch("integrations.welcome.TemporaryDirectory", side_effect=directory):
            with self.client:
                self.post("start", name="Jo", goal="Guess")
                self.wait("waiting")
                self.assertTrue(homes[0].is_dir())
                self.assertFalse(self.model.closed)
            self.assertFalse(homes[0].exists())
