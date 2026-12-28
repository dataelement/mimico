"""Exercise the DSH startup guard before it can read a workspace plugin."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from plugins.revisions import activate


class WorkerIsolation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.marker = self.root / ".dockerenv"
        self.marker.touch()
        self.names = []
        self.enterContext(patch.object(activate, "_DOCKER", self.marker))
        self.enterContext(patch.object(activate, "_NET", self.root))
        self.enterContext(
            patch.object(activate.socket, "if_nameindex", return_value=self.names)
        )
        self.options = self.enterContext(
            patch.object(activate, "_options", return_value=[])
        )
        self.factory = Mock()
        self.link("lo", 772, flags=0x9, state="unknown")

    def link(self, name, kind, flags=0x80, state="down"):
        self.names.append((len(self.names) + 1, name))
        link = self.root / name
        link.mkdir()
        (link / "type").write_text(f"{kind}\n")
        (link / "flags").write_text(f"{flags:#x}\n")
        (link / "operstate").write_text(f"{state}\n")
        return link

    def assert_blocked(self):
        with (
            self.assertRaises(activate.NetworkIsolationError),
            activate.open_harness(self.factory, home=self.root),
        ):
            self.fail("SDK should not start")
        self.options.assert_not_called()
        self.factory.assert_not_called()

    def test_loopback_only(self):
        with activate.open_harness(self.factory, home=self.root):
            self.factory.return_value.start.assert_called_once()

    def test_docker_desktop_fallback_devices(self):
        for name, kind in (
            ("gre0", 778),
            ("tunl0", 768),
            ("sit0", 776),
            ("gretap0", 1),
            ("ip6gretap0", 1),
            ("erspan0", 1),
            ("ip6erspan0", 1),
            ("ip_vti0", 768),
            ("ip6_vti0", 769),
            ("ip6tnl0", 769),
            ("ip6gre0", 823),
        ):
            self.link(name, kind)
        with activate.open_harness(self.factory, home=self.root):
            self.factory.return_value.start.assert_called_once()
        self.factory.return_value.close.assert_called_once()
        self.link("eth0", 1, flags=0x1003, state="up")
        self.options.reset_mock()
        self.factory.reset_mock()
        self.assert_blocked()

    def test_down_unknown_device_is_still_rejected(self):
        self.link("gre1", 778)
        self.assert_blocked()

    def test_name_and_operstate_alone_are_insufficient(self):
        link = self.link("gre0", 778)
        for prop, invalid in (
            ("type", "1"),
            ("flags", "0x81"),  # Administratively up, no carrier.
            ("flags", "invalid"),
            ("operstate", "up"),
            ("operstate", "unknown"),
        ):
            with self.subTest(prop=prop, invalid=invalid):
                path = link / prop
                old = path.read_text()
                path.write_text(invalid)
                self.assert_blocked()
                path.write_text(old)
        (link / "flags").unlink()
        self.assert_blocked()

    def test_missing_container_or_interface_information(self):
        self.marker.unlink()
        self.assert_blocked()
        self.marker.touch()
        with patch.object(activate.socket, "if_nameindex", side_effect=OSError):
            self.assert_blocked()
        (self.root / "lo" / "flags").write_text("0x1")
        self.assert_blocked()
        self.names.clear()
        self.assert_blocked()
