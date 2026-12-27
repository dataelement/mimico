"""Optional name game. The answer stays in the host, outside both agent homes."""

import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from tempfile import TemporaryDirectory
from threading import RLock

from fastapi import APIRouter, HTTPException

from mimico.engine import Engine

MAX_ATTEMPTS = 10
LETTERS = re.compile("[A-Za-z]{1,18}")


def positions(answer, guess):
    """One-based matches. Reserve exact hits before consuming other letters."""
    unused = list(answer.upper())
    result = [None] * len(guess)
    for i, letter in enumerate(guess):
        if unused[i] == letter:
            result[i] = i + 1
            unused[i] = None
    for i, letter in enumerate(guess):
        if result[i] is None and letter in unused:
            j = unused.index(letter)
            result[i] = j + 1
            unused[j] = None
    return result


class Game:
    def __init__(self, lock, name, goal):
        self.lock = lock
        self.name = name
        self.goal = goal
        self.length = len(name)
        self.attempts = []
        self.status = "running"
        self.reply = ""
        self.home = None
        self.trial = None

    def judge(self, payload):
        with self.lock:
            if self.status != "running":
                raise ValueError("Game over")
            guess = payload.get("guess") if isinstance(payload, dict) else None
            if (
                not isinstance(guess, str)
                or len(payload) != 1
                or len(guess) != self.length
                or not LETTERS.fullmatch(guess)
            ):
                raise ValueError(f"Expected one guess of {self.length} letters A-Z")
            guess = guess.upper()
            row = {"guess": guess, "positions": positions(self.name, guess)}
            self.attempts.append(row)
            won = guess == self.name.upper()
            remaining = MAX_ATTEMPTS - len(self.attempts)
            if won or not remaining:
                self.status = "won" if won else "limit"
                self.trial.exiting = True  # end cycle after the current tool receipt
            return dict(**row, won=won, remaining=remaining)

    def play(self, model):
        """One ordinary wake. Keep the isolated checkpoint only while waiting."""
        with self.lock:
            if self.status != "running":
                self.close()
                return
        reply = ""
        outcome = "error"
        try:
            if self.trial is None:
                self.home = TemporaryDirectory(prefix="mimico-welcome-")
                trial = Engine(self.home.name, model=model, template="minimal")
                with self.lock:
                    self.trial = trial
                    if self.status != "running":
                        return
                trial.assets.attach(
                    "guess",
                    f'Judge an English name guess. Name length {self.length}. Payload {{"guess":"..."}} must contain '
                    f"{self.length} A-Z letters, case insensitive. Returns guess, "
                    "positions (one 1-based answer index per letter or null, exact "
                    "matches first, then left to right, each index used once), "
                    f"won (exact name), remaining (out of {MAX_ATTEMPTS} guesses).",
                    self.judge,
                    parameters={
                        "type": "object",
                        "required": ["guess"],
                        "additionalProperties": False,
                        "properties": {
                            "guess": {
                                "type": "string",
                                "pattern": f"^[a-zA-Z]{{{self.length}}}$",
                            }
                        },
                    },
                )
                self.goal_id = trial.goal(title=self.goal)["id"]
            else:
                trial = self.trial
                trial.goal(id=self.goal_id, status="active")

            before = trial.s.one("SELECT max(id) AS id FROM events")["id"]
            trial.cycle("root")
            if trial.s.agent("root")["status"] != "error":
                outcome = "waiting"
            # Only user-facing events, never checkpoints, tool traces or exceptions.
            public = trial.s.all(
                "SELECT text FROM events WHERE id>? AND kind IN ('contact','answer') "
                "AND trim(text) != '' ORDER BY id DESC LIMIT 1",
                before,
            )
            if public and not re.search(
                r"<(?:think|analysis|reasoning|\|channel\|>analysis)",
                public[0]["text"],
                re.IGNORECASE,
            ):
                reply = public[0]["text"][:2000]
        finally:
            with self.lock:
                if self.status == "running":
                    self.status = outcome
                if self.status not in ("stopped", "error"):
                    self.reply = reply
                if self.status != "waiting":
                    self.close()

    def close(self):
        if self.status != "won":
            self.name = ""
        if self.trial is not None:
            self.trial.model = None  # the main service owns the shared provider
            self.trial.close()
            self.trial = None
        if self.home is not None:
            self.home.cleanup()
            self.home = None

    def stop(self):
        if self.status in ("running", "waiting"):
            waiting = self.status == "waiting"
            self.status = "stopped"
            self.name = self.reply = ""
            if waiting:
                self.close()
            elif self.trial is not None:
                # The worker owns cleanup until any in-flight model call returns.
                self.trial.exiting = True


def register(app):
    app.state.start_page = "/welcome.html"
    host = app.state.engine
    lock = RLock()
    game = None
    # Stopping cannot cancel a provider request already in flight. Never
    # consume the scheduler's workers while waiting for a previous request.
    worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="welcome")

    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            if game:
                with lock:
                    game.stop()
            worker.shutdown()

    router = APIRouter(prefix="/api/welcome", lifespan=lifespan)

    @router.get("")
    def snapshot():
        with lock:
            result = {
                "model": getattr(host.model, "model", None),
                "status": game.status if game else "ready",
                "length": game.length if game else 0,
                "attempts": list(game.attempts) if game else [],
            }
            if game and game.status == "won":
                result["answer"] = game.name
            if game and game.reply:
                result["reply"] = game.reply
            return result

    @router.post("/start")
    def start(body: dict):
        nonlocal game
        name, goal = body.get("name"), body.get("goal")
        if not isinstance(name, str) or not LETTERS.fullmatch(name):
            raise HTTPException(400, "Use 1–18 letters A–Z")
        if not isinstance(goal, str) or not goal.strip() or len(goal) > 3000:
            raise HTTPException(400, "Expected a goal of 1–3000 characters")
        with lock:
            if host.model is None:
                raise HTTPException(409, "No model configured")
            if game and game.status in ("running", "waiting"):
                raise HTTPException(409, "Stop the current game first")
            game = Game(lock, name, goal)
            worker.submit(game.play, host.model)
            return snapshot()

    @router.post("/stop")
    def stop():
        with lock:
            if game:
                game.stop()
            return snapshot()

    @router.post("/continue")
    def resume():
        with lock:
            if not game or game.status != "waiting":
                raise HTTPException(409, "No game waiting")
            if host.model is None:
                raise HTTPException(409, "No model configured")
            game.status = "running"
            game.reply = ""
            worker.submit(game.play, host.model)
            return snapshot()

    app.include_router(router)
