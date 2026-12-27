"""Single-instance entry point."""

import argparse
import importlib
import os
from pathlib import Path

import uvicorn

from .api import create


def main():
    p = argparse.ArgumentParser(prog="python -m mimico")
    p.add_argument("--bind", default=os.getenv("MIMICO_BIND", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("MIMICO_PORT", "3000")))
    p.add_argument(
        "--profile",
        choices=["mimico", "native"],
        help="New homes default to DSH (mimico), except local GGUF. Existing homes retain their runtime.",
    )
    p.add_argument("--gguf", type=Path, help="Local Qwen3 GGUF file")
    p.add_argument("--label", help="Name to display for the local model")
    p.add_argument(
        "--examples",
        action="store_true",
        help="Install the bundled simulated dashboards",
    )
    p.add_argument(
        "--extension",
        action="append",
        default=[],
        metavar="MODULE",
        help="Trusted Python module with register(app); repeat to load more",
    )
    args = p.parse_args()
    if args.gguf:
        if not args.gguf.is_file():
            p.error("GGUF file not found")
        os.environ["MIMICO_GGUF"] = str(args.gguf.resolve())
    if args.label:
        os.environ["MIMICO_LOCAL_NAME"] = args.label
    app = create(
        profile=args.profile or "auto",
        extensions=[importlib.import_module(name).register for name in args.extension],
    )
    engine = app.state.engine
    if args.examples:
        from .store import ROOT

        for path in sorted((ROOT / "examples").glob("*/meta.json")):
            key = path.parent.name
            if not engine.s.all("SELECT 1 FROM versions WHERE name=?", key):
                engine.assets.example(key)
    uvicorn.run(app, host=args.bind, port=args.port, access_log=False)


if __name__ == "__main__":
    main()
