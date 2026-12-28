"""Byte forwarding shared by the console and the DSH loopback adapter."""

import os
import select
import socket
import socketserver
import threading
import time
from contextlib import contextmanager


def relay(client, upstream, allowed):
    """Bound both bandwidth consumption and the life of a CONNECT tunnel."""
    remaining = 32 * 1024 * 1024
    deadline = time.monotonic() + 120
    peers = {client: upstream, upstream: client}
    try:
        for sock in peers:
            sock.settimeout(5)
        while peers and remaining and time.monotonic() < deadline and allowed():
            for source in select.select(list(peers), [], [], 0.5)[0]:
                if not allowed() or not remaining:
                    return
                data = source.recv(min(65536, remaining))
                if not data:
                    peers.pop(source).shutdown(socket.SHUT_WR)
                    continue
                peers[source].sendall(data)
                remaining -= len(data)
    except OSError:
        # Peers can close independently, including when the session is stopped.
        return


@contextmanager
def worker_proxy(enabled):
    """Give standard HTTPS clients a local proxy inside the network namespace.

    The worker is untrusted. All policy is enforced on the console side of
    the per-session Unix socket, even if a program connects to it directly.
    """
    if not enabled:
        yield
        return
    active = threading.Event()

    class Bridge(socketserver.BaseRequestHandler):
        def handle(self):
            with socket.socket(socket.AF_UNIX) as upstream:
                upstream.settimeout(5)
                upstream.connect("/run/mimico-web/proxy.sock")
                relay(self.request, upstream, active.is_set)

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Bridge) as server:
        server.daemon_threads = True
        address = f"http://127.0.0.1:{server.server_address[1]}"
        os.environ["https_proxy"] = os.environ["HTTPS_PROXY"] = address
        os.environ["no_proxy"] = os.environ["NO_PROXY"] = "localhost,127.0.0.1,::1"
        bundle = "/run/mimico-web/ca.pem"
        if os.path.isfile(bundle):
            os.environ["SSL_CERT_FILE"] = os.environ["REQUESTS_CA_BUNDLE"] = bundle
        active.set()
        thread = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
        thread.start()
        try:
            yield
        finally:
            active.clear()
            server.shutdown()
            thread.join()
