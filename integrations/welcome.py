"""Optional name game. The answer stays in the host, outside both agent homes."""

import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from tempfile import TemporaryDirectory
from threading import RLock

from fastapi import APIRouter, HTTPException

from mimico.engine import Engine

MAX_ATTEMPTS = 26
MAX_STRATEGY = 140
LETTERS = re.compile("[A-Za-z]{1,18}")
LANGUAGES = {
    "en": "English",
    "zh": "Simplified Chinese",
    "ja": "Japanese",
    "es": "Spanish",
    "fr": "French",
}


def game_language(body, default=None):
    if "language" not in body:
        return default
    code = body["language"]
    if not isinstance(code, str) or code not in LANGUAGES:
        raise HTTPException(400, "Unsupported language")
    return LANGUAGES[code]


def matches(answer, guess):
    """Reveal only exact hits, never whether a letter occurs elsewhere."""
    return [a == b for a, b in zip(answer.upper(), guess.upper(), strict=True)]


def public_strategy(value):
    """Only the opt-in, single-line player caption can accompany a guess."""
    if (
        not isinstance(value, str)
        or len(value) > MAX_STRATEGY
        or not value.isprintable()
        or re.search(
            r"[<>]|```|\[/?(?:think|analysis|reasoning)\]|"
            r"(?:reasoning_content|analysis|thinking|reasoning)\s*[:=]|"
            r"\b(?:sk-|Bearer\s+|gh[pousr]_|github_pat_|tvly-)[\w-]{10,}",
            value,
            re.IGNORECASE,
        )
    ):
        return ""
    return value.strip()


class Game:
    def __init__(self, lock, name, goal, model_id, language):
        self.lock = lock
        self.model_id = model_id
        self.language = language
        self.name = name
        self.goal = goal
        self.length = len(name)
        self.confirmed = ["_"] * self.length
        self.attempts = []
        self.status = "running"
        self.reply = ""
        self.home = None
        self.trial = None

    def guess_description(self):
        return (
            f"Judge an English name guess. Name length {self.length}. "
            "Any sequence of that many A-Z letters is valid, including "
            "repeats and nonwords. Returns guess, matches (one boolean "
            "per letter, true only at the correct position, ignoring case), "
            "confirmed (all exact hits so far, _ for unknown positions), "
            f"won (all match), remaining (out of {MAX_ATTEMPTS} guesses). "
            "Write public strategy captions and replies to the player in "
            f"{self.language or 'the language of the goal'}."
        )

    def judge(self, payload):
        with self.lock:
            if self.status != "running":
                raise ValueError("Game over")
            guess = payload.get("guess") if isinstance(payload, dict) else None
            if (
                not isinstance(guess, str)
                or payload.keys() - {"guess", "strategy"}
                or len(guess) != self.length
                or not LETTERS.fullmatch(guess)
            ):
                raise ValueError(f"Expected one guess of {self.length} letters A-Z")
            guess = guess.upper()
            hits = matches(self.name, guess)
            # Summarize only previously observed hits, even if a later guess
            # misses a known position. A misplaced letter reveals nothing.
            for i, hit in enumerate(hits):
                if hit:
                    self.confirmed[i] = guess[i]
            row = {
                "guess": guess,
                "matches": hits,
                "confirmed": "".join(self.confirmed),
            }
            # Keep the optional caption on the player's board, not in feedback
            # from the judge. Never derive a caption from the model transcript.
            strategy = public_strategy(payload.get("strategy"))
            self.attempts.append({**row, "strategy": strategy} if strategy else row)
            won = all(row["matches"])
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
                    self.guess_description(),
                    self.judge,
                    parameters={
                        "type": "object",
                        "required": ["guess"],
                        "additionalProperties": False,
                        "properties": {
                            "guess": {
                                "type": "string",
                                "pattern": f"^[a-zA-Z]{{{self.length}}}$",
                            },
                            "strategy": {
                                "type": "string",
                                "maxLength": MAX_STRATEGY,
                                "description": (
                                    "Optional public caption for the player. Briefly "
                                    "name the approach for this guess. Omit "
                                    "private reasoning."
                                ),
                            },
                        },
                    },
                )
                self.goal_id = trial.goal(title=self.goal)["id"]
            else:
                trial = self.trial
                # Refresh the trial tool only. The goal and past moves stay intact.
                trial.assets.external["guess"]["description"] = self.guess_description()
                trial.goal(id=self.goal_id, status="active")

            before = trial.s.one("SELECT max(id) AS id FROM events")["id"]
            previous_attempts = len(self.attempts)
            trial.cycle("root")
            agent = trial.s.agent("root")
            # Reaching the host's per-wake budget after making progress is a
            # pause. Keep the checkpoint and wait for an explicit continuation.
            if agent["status"] != "error" or (
                agent["step"] == 2 * trial.limit
                and len(self.attempts) > previous_attempts
            ):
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
                "max_attempts": MAX_ATTEMPTS,
                "attempts": list(game.attempts) if game else [],
            }
            if game:
                result["game_model"] = game.model_id
            if game and game.status == "won":
                result["answer"] = game.name
            if game and game.reply:
                result["reply"] = game.reply
            return result

    @router.post("/start")
    def start(body: dict):
        nonlocal game
        name, goal = body.get("name"), body.get("goal")
        language = game_language(body)
        if not isinstance(name, str) or not LETTERS.fullmatch(name):
            raise HTTPException(400, "Use 1–18 letters A–Z")
        if not isinstance(goal, str) or not goal.strip() or len(goal) > 3000:
            raise HTTPException(400, "Expected a goal of 1–3000 characters")
        with lock:
            model = host.model
            if model is None:
                raise HTTPException(409, "No model configured")
            if game and game.status in ("running", "waiting"):
                raise HTTPException(409, "Stop the current game first")
            game = Game(lock, name, goal, getattr(model, "model", None), language)
            worker.submit(game.play, model)
            return snapshot()

    @router.post("/stop")
    def stop():
        with lock:
            if game:
                game.stop()
            return snapshot()

    @router.post("/continue")
    def resume(body: dict | None = None):
        with lock:
            if not game or game.status != "waiting":
                raise HTTPException(409, "No game waiting")
            if host.model is None:
                raise HTTPException(409, "No model configured")
            game.language = game_language(body or {}, game.language)
            game.status = "running"
            game.reply = ""
            worker.submit(game.play, host.model)
            return snapshot()

    app.include_router(router)
