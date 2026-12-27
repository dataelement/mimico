"""Entrypoint for the isolated container. Only model request data crosses stdio."""

import base64
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from deepseek_harness import DeepSeekHarness


class Bridge(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/v1/messages" or not 0 < size <= 2_000_000:
            self.send_error(400)
            return
        print(json.dumps({"request": json.loads(self.rfile.read(size))}), flush=True)
        data = json.loads(sys.stdin.readline())
        body = base64.b64decode(data["body"])
        self.send_response(200)
        self.send_header("Content-Type", data["type"])
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    request = json.loads(sys.stdin.readline())
    home = Path(os.environ["DSH_HOME"])
    home.mkdir(parents=True, exist_ok=True)
    with HTTPServer(("127.0.0.1", 0), Bridge) as bridge:
        threading.Thread(target=bridge.serve_forever, daemon=True).start()
        with DeepSeekHarness(
            cwd="/work",
            dsh_home=str(home),
            provider="deepseek-official",
            model=request["model"],
            profile="sdk-minimal",
            api_key="local-placeholder",
            base_url=f"http://127.0.0.1:{bridge.server_port}",
            patches=("/opt/mimico/context.patch.yml",) if request["no_compact"] else (),
            max_tokens=4096,
        ) as harness:
            result = harness.run(
                "Task from Mimico:\n" + request["task"], session_id=request["session"]
            )
        if result.finish_reason not in (None, "completed"):
            raise RuntimeError("incomplete response")
        print(json.dumps({"response": result.final_response}), flush=True)


if __name__ == "__main__":
    main()
