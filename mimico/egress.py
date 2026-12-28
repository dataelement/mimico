"""Per-session public CONNECT proxy. The isolated worker has no IP route to the host."""

import ipaddress
import os
import re
import socket
import socketserver
import ssl
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit

from profiles.mimico.tunnel import relay

# Include platform endpoints and transition ranges whose classification differs
# between Python releases. Only globally routed unicast destinations are eligible.
_EXCLUDED = tuple(
    map(
        ipaddress.ip_network,
        (
            "168.63.129.16/32",
            "192.0.0.0/24",
            "192.88.99.0/24",
            "2001::/23",
            "2002::/16",
        ),
    )
)
_V6_UNICAST = ipaddress.ip_network("2000::/3")
_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}")
_INTERNAL = (
    ".localhost",
    ".local",
    ".internal",
    ".localdomain",
    ".lan",
    ".home",
    ".arpa",
)


def public_hostname(host):
    return bool(
        len(host) <= 253 and _HOST.fullmatch(host) and not host.endswith(_INTERNAL)
    )


def _addresses(host):
    if host.startswith("["):
        addresses = [ipaddress.IPv6Address(host[1:-1])]
    else:
        try:
            addresses = [ipaddress.IPv4Address(host)]
        except ValueError:
            host = host.lower().removesuffix(".")
            if not public_hostname(host):
                raise ValueError from None
            # An absolute name avoids the host's private DNS search suffixes.
            records = socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM)
            addresses = [ipaddress.ip_address(record[4][0]) for record in records]

    # Reject the whole answer if even one address falls outside the policy.
    for address in addresses:
        if (
            not address.is_global
            or address.is_multicast
            or address.is_reserved
            or (address.version == 6 and address not in _V6_UNICAST)
            or any(address in network for network in _EXCLUDED)
        ):
            raise ValueError
    return addresses


def _upstream(proxy, address, timeout):
    """Use the console's HTTP proxy without delegating target DNS to it."""
    url = urlsplit(proxy)
    if (
        url.scheme != "http"
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or url.path not in ("", "/")
    ):
        raise ValueError("Expected an HTTP proxy without credentials")
    connection = HTTPConnection(url.hostname, url.port, timeout=timeout)
    connection.set_tunnel(str(address), 443)
    try:
        connection.connect()
        return connection.sock
    except (HTTPException, OSError) as exc:
        connection.close()
        raise OSError from exc


def _connect(addresses):
    """Pin the connection to a validated numeric address. No second DNS lookup."""
    proxy = os.getenv("https_proxy") or os.getenv("HTTPS_PROXY")
    deadline = time.monotonic() + 10
    for address in addresses:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        timeout = min(remaining, 4)
        if proxy:
            try:
                return _upstream(proxy, address, timeout)
            except ValueError as exc:
                raise OSError from exc
            except OSError:
                continue
        family = socket.AF_INET if address.version == 4 else socket.AF_INET6
        try:
            sock = socket.socket(family, socket.SOCK_STREAM)
        except OSError:
            # The console may lack IPv6 even when the resolver returns AAAA.
            continue
        try:
            sock.settimeout(timeout)
            sock.connect((str(address), 443))
            return sock
        except OSError:
            sock.close()
    raise OSError


class PublicHTTPSConnection(HTTPSConnection):
    """Use the same public address checks for credentialed host requests."""

    def connect(self):
        raw = _connect(_addresses(self.host))
        try:
            raw.settimeout(self.timeout)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        finally:
            raw.close()  # wrap_socket takes ownership on success


def _read_host(client):
    header = bytearray()
    deadline = time.monotonic() + 5
    while b"\r\n\r\n" not in header:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or len(header) >= 8192:
            raise ValueError
        client.settimeout(remaining)
        part = client.recv(8192 - len(header))
        if not part:
            raise ValueError
        header.extend(part)
    line = header.split(b"\r\n", 1)[0]
    match = re.fullmatch(
        rb"CONNECT (\[[a-fA-F0-9:.]+\]|[a-zA-Z0-9.-]+):443 HTTP/1\.[01]", line
    )
    if not match or not header.endswith(b"\r\n\r\n"):
        raise ValueError
    # Proxy headers (including any credentials) are never forwarded.
    return match[1].decode("ascii")


def _handle(client, _, server):
    try:
        host = _read_host(client)
        if not server.allowed():
            raise ValueError
        addresses = _addresses(host)
        if not server.allowed():
            raise ValueError
        upstream = _connect(addresses)
    except ValueError:
        client.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
        return
    except OSError:
        client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
        return
    with upstream:
        if server.allowed():
            client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            relay(client, upstream, server.allowed)


class _Proxy(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True
    # Bound threads even when a resolver is slow across multiple sessions.
    slots = threading.BoundedSemaphore(16)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        # Never log request content, targets or network exception details.
        pass


def _export_roots(directory):
    # Corporate proxies may use a custom trust store. Never copy or mount
    # the original file, which might contain unrelated keys or certificates.
    if bundle := os.getenv("SSL_CERT_FILE"):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cafile=bundle)
        roots = context.get_ca_certs(binary_form=True)
        if roots:
            (directory / "ca.pem").write_text(
                "".join(ssl.DER_cert_to_PEM_cert(cert) for cert in roots)
            )


@contextmanager
def serve(directory: Path, allowed: Callable[[], bool]):
    _export_roots(directory)
    path = directory / "proxy.sock"
    stopped = threading.Event()
    with _Proxy(str(path), _handle) as server:
        path.chmod(0o600)
        server.allowed = lambda: not stopped.is_set() and allowed()
        thread = threading.Thread(
            target=server.serve_forever, args=(0.05,), daemon=True
        )
        thread.start()
        try:
            yield
        finally:
            stopped.set()
            server.shutdown()
            thread.join()
            path.unlink(missing_ok=True)
