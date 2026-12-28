import ipaddress
import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from mimico import egress


class PublicProxyTest(unittest.TestCase):
    def setUp(self):
        self.access = threading.Event()
        self.access.set()
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.directory / "proxy.sock"
        self.enterContext(egress.serve(self.directory, self.access.is_set))
        # No test can reach a real resolver or public service.
        self.dns = self.enterContext(patch("mimico.egress.socket.getaddrinfo"))
        self.connect = self.enterContext(patch("mimico.egress._connect"))

    def open(self):
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.settimeout(2)
        client.connect(str(self.path))
        return client

    def status(self, line):
        with self.open() as client:
            client.sendall(line + b"\r\n\r\n")
            return client.recv(512).split()[1]

    def test_bad_requests_never_resolve(self):
        for line in (
            b"GET https://example.org HTTP/1.0",
            b"CONNECT example.org:80 HTTP/1.1",
            b"CONNECT user@example.org:443 HTTP/1.1",
            b"CONNECT localhost:443 HTTP/1.0",
            b"CONNECT HOST.DOCKER.INTERNAL.:443 HTTP/1.1",
            b"CONNECT metadata.google.internal:443 HTTP/1.1",
            b"CONNECT printer.local:443 HTTP/1.1",
            b"CONNECT 127.1:443 HTTP/1.1",
            b"CONNECT 2130706433:443 HTTP/1.1",
            b"CONNECT [fe80::1%eth0]:443 HTTP/1.1",
            b"CONNECT example.org:443 HTTP/1.1\r\nX: " + b"a" * 8192,
        ):
            with self.subTest(line=line[:48]):
                self.assertEqual(self.status(line), b"403")
        self.dns.assert_not_called()
        self.connect.assert_not_called()

    def test_non_public_literals_never_connect(self):
        for host in (
            "127.0.0.1",
            "0.0.0.0",
            "10.10.0.1",
            "100.64.0.1",
            "172.16.1.3",
            "192.168.65.2",
            "198.18.0.1",
            "169.254.169.254",
            "168.63.129.16",
            "192.0.0.8",
            "192.88.99.1",
            "224.0.0.1",
            "255.255.255.255",
            "[::]",
            "[::1]",
            "[::ffff:127.0.0.1]",
            "[::ffff:8.8.8.8]",
            "[64:ff9b::7f00:1]",
            "[2002:7f00:1::]",
            "[2001::1]",
            "[fe80::1]",
            "[fc00::1]",
            "[fec0::1]",
            "[ff02::1]",
        ):
            with self.subTest(host=host):
                self.assertEqual(
                    self.status(f"CONNECT {host}:443 HTTP/1.0".encode()), b"403"
                )
        self.dns.assert_not_called()
        self.connect.assert_not_called()

    def test_one_private_dns_record_rejects_entire_answer(self):
        self.dns.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00::2", 443, 0, 0)),
        ]
        self.assertEqual(self.status(b"CONNECT sample.org:443 HTTP/1.1"), b"403")
        self.connect.assert_not_called()

    def test_forwards_only_payload_and_pins_dns(self):
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.dns.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                6,
                "",
                ("2606:4700::1111", 443, 0, 0),
            ),
        ]
        self.connect.return_value, peer = socket.socketpair()
        with peer, self.open() as client:
            peer.settimeout(2)
            client.sendall(
                b"CONNECT Sample.org:443 HTTP/1.1\r\nProxy-Authorization: secret\r\n\r\n"
            )
            self.assertIn(b" 200 ", client.recv(128))
            self.dns.assert_called_once_with(
                "sample.org.", 443, type=socket.SOCK_STREAM
            )
            self.connect.assert_called_once_with(
                [
                    ipaddress.ip_address("93.184.216.34"),
                    ipaddress.ip_address("2606:4700::1111"),
                ]
            )
            client.sendall(b"hello")
            self.assertEqual(peer.recv(64), b"hello")
            peer.sendall(b"reply")
            self.assertEqual(client.recv(64), b"reply")
            self.access.clear()
            self.assertEqual(peer.recv(64), b"")

    def test_startup_and_revocation_during_resolution(self):
        self.access.clear()
        self.assertEqual(self.status(b"CONNECT example.org:443 HTTP/1.1"), b"403")
        self.dns.assert_not_called()
        self.access.set()

        def revoke(*args, **kwargs):
            self.access.clear()
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

        self.dns.side_effect = revoke
        self.assertEqual(self.status(b"CONNECT example.org:443 HTTP/1.1"), b"403")
        self.connect.assert_not_called()

    def test_failed_resolution_or_connect(self):
        self.dns.side_effect = socket.gaierror("private details")
        self.assertEqual(self.status(b"CONNECT example.org:443 HTTP/1.1"), b"502")
        self.connect.assert_not_called()
        self.connect.side_effect = OSError
        self.assertEqual(self.status(b"CONNECT [2606:4700::1111]:443 HTTP/1.0"), b"502")
        self.assertEqual(self.dns.call_count, 1)
        self.connect.assert_called_once_with([ipaddress.ip_address("2606:4700::1111")])


class TransportTest(unittest.TestCase):
    @patch.dict(os.environ, https_proxy="", HTTPS_PROXY="")
    def test_numeric_fallback_without_new_dns_lookup(self):
        destinations = [
            ipaddress.ip_address("2606:4700::1111"),
            ipaddress.ip_address("93.184.216.34"),
        ]
        first, second = Mock(), Mock()
        first.connect.side_effect = TimeoutError
        with (
            patch("socket.socket", side_effect=[first, second]),
            patch("socket.getaddrinfo") as dns,
        ):
            self.assertIs(egress._connect(destinations), second)
            dns.assert_not_called()
        first.close.assert_called_once()
        second.connect.assert_called_once_with(("93.184.216.34", 443))

    @patch.dict(os.environ, https_proxy="http://proxy.test:3128")
    def test_upstream_proxy_only_receives_pinned_ip_and_never_falls_back(self):
        ip = ipaddress.ip_address("93.184.216.34")
        with (
            patch.object(egress, "HTTPConnection") as http,
            patch("socket.socket") as direct,
        ):
            connection = http.return_value
            self.assertIs(egress._connect([ip]), connection.sock)
            connection.set_tunnel.assert_called_once_with(str(ip), 443)
            connection.connect.side_effect = OSError
            with self.assertRaises(OSError):
                egress._connect([ip])
            direct.assert_not_called()

    def test_export_only_public_certificates_from_custom_trust_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (
                patch.dict(os.environ, SSL_CERT_FILE="custom.pem"),
                patch.object(egress.ssl, "SSLContext") as context,
            ):
                context.return_value.get_ca_certs.return_value = [b"public cert"]
                egress._export_roots(root)
                context.return_value.load_verify_locations.assert_called_once_with(
                    cafile="custom.pem"
                )
                exported = (root / "ca.pem").read_text()
                self.assertEqual(
                    egress.ssl.PEM_cert_to_DER_cert(exported), b"public cert"
                )

    def test_close_stops_existing_session_and_removes_endpoint(self):
        with tempfile.TemporaryDirectory() as base:
            path = Path(base) / "proxy.sock"
            upstream, peer = socket.socketpair()
            peer.settimeout(2)
            with (
                peer,
                socket.socket(socket.AF_UNIX) as client,
                patch.object(egress, "_connect", return_value=upstream),
            ):
                with egress.serve(Path(base), lambda: True):
                    client.settimeout(2)
                    client.connect(str(path))
                    client.sendall(b"CONNECT 93.184.216.34:443 HTTP/1.0\r\n\r\n")
                    self.assertIn(b" 200 ", client.recv(128))
                self.assertFalse(path.exists())
                self.assertEqual(peer.recv(64), b"")
