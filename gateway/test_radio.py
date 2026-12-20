from dataclasses import replace
from unittest.mock import patch

from tools import setup_camera as pc
from .radio import FakeRadio, render
from .mock import ORIGIN
from .test_mock import Fixture, STATUS


class RadioTests(Fixture):
    def setUp(self):
        super().setUp()
        self.radio = FakeRadio()
        self.camera.radio = self.radio

    def closed(self):
        super().closed()
        self.assertFalse(self.radio.online or self.radio.services)

    def test_policy(self):
        self.start()
        self.assertTrue(self.radio.online)
        raw = self.active.read_bytes()
        plan = render(raw)
        lines = plan.hostapd.splitlines()
        self.assertEqual(len(lines), 16)
        values = dict(line.split("=", 1) for line in lines)
        data = pc.decode(raw)
        self.assertTrue(values.pop("ssid") == data["ssid"] and
                        values.pop("wpa_passphrase") == data["key"])
        self.assertTrue(data["key"] not in repr(plan) and data["ssid"] not in repr(plan))
        self.assertTrue(values == {
            "interface": "wlan0", "driver": "nl80211", "country_code": "JP",
            "ieee80211d": "1", "hw_mode": "g", "channel": "6", "max_num_sta": "1",
            "ap_isolate": "1", "auth_algs": "1", "wpa": "2",
            "wpa_key_mgmt": "WPA-PSK", "wpa_pairwise": "CCMP",
            "rsn_pairwise": "CCMP", "wps_state": "0"})
        self.assertEqual(plan.address, "192.168.4.1/24")
        self.assertEqual(plan.dhcp.splitlines(), [
            "interface=wlan0", "bind-interfaces", "except-interface=lo", "port=0",
            "no-resolv", "dhcp-range=192.168.4.2,192.168.4.2,255.255.255.0,10m",
            "dhcp-lease-max=1", "dhcp-option=option:router", "dhcp-option=option:dns-server"])

    def test_devices_and_routing(self):
        self.start()
        for name, value in (("device", None), ("device", "wlan1"), ("device", "eth0"),
                            ("ap_supported", False), ("bridged", True),
                            ("ipv4_forward", True), ("ipv6_forward", True),
                            ("ipv4_forward", None)):
            with patch.object(self.radio, name, value):
                self.closed()

    def test_no_fallback(self):
        self.closed()
        self.start()
        raw = self.active.read_bytes()
        for field, value in (("key", ""), ("ssid", "KidsCam-00000000\nwpa=0"),
                             ("key", "a" * 19 + "\n")):
            self.active.write_bytes(pc.encode(dict(pc.decode(raw), **{field: value})))
            self.closed()
        self.active.write_bytes(raw)
        self.source.write_bytes(b"broken")
        self.closed()
        self.source.unlink()
        with patch("secrets.token_bytes", side_effect=OSError):
            self.closed()
        with patch("gateway.importer.pc.sync_directory", side_effect=OSError):
            self.closed()

    def test_service_failure(self):
        self.start()
        for stage in ("address", "dhcp", "hostapd", "health"):
            self.radio.fail_at = stage
            self.closed()
        self.radio.fail_at = None
        self.assertTrue(self.camera.boot())
        self.assertTrue(self.radio.online)

    def test_runtime_random_failure(self):
        client = self.start()
        with patch("secrets.token_urlsafe", side_effect=OSError):
            self.assertEqual(client.get(STATUS, base_url=ORIGIN).status_code, 503)
        self.assertFalse(self.radio.online or self.radio.services or self.camera.enabled)
        self.assertEqual(self.camera.shutter(0), "captured")

    def test_plan_tamper(self):
        self.start()
        plan = render(self.active.read_bytes())
        for changed in (replace(plan, hostapd=plan.hostapd + "wpa=0\n"),
                        replace(plan, dhcp=plan.dhcp + "interface=eth0\n"),
                        replace(plan, address="0.0.0.0")):
            with patch.object(self.radio, "stage", return_value=changed):
                self.closed()
