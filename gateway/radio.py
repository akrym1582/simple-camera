"""In-memory host policy. No system commands, files, sockets or real adapters."""
from dataclasses import dataclass

from tools import setup_camera as pc


@dataclass(frozen=True, repr=False)
class Plan:
    address: str
    hostapd: str
    dhcp: str


def render(raw):
    # Canonical decoding also limits both substitutions to safe ASCII alphabets.
    data = pc.decode(raw)
    return Plan("192.168.4.1/24", f"""interface=wlan0
driver=nl80211
country_code=JP
ieee80211d=1
hw_mode=g
channel=6
max_num_sta=1
ap_isolate=1
auth_algs=1
wpa=2
wpa_key_mgmt=WPA-PSK
wpa_pairwise=CCMP
rsn_pairwise=CCMP
wps_state=0
ssid={data['ssid']}
wpa_passphrase={data['key']}
""", """interface=wlan0
bind-interfaces
except-interface=lo
port=0
no-resolv
dhcp-range=192.168.4.2,192.168.4.2,255.255.255.0,10m
dhcp-lease-max=1
dhcp-option=option:router
dhcp-option=option:dns-server
""")


class FakeRadio:
    """Models preconditions and rollback. No configuration survives a call."""
    def __init__(self):
        self.device = "wlan0"
        self.ap_supported = True
        self.ipv4_forward = False
        self.ipv6_forward = False
        self.bridged = False
        self.fail_at = None
        self.stop()

    def stop(self):
        self.online = False
        self.services = []

    def stage(self, plan):
        # Model reading the temporary configuration back before activation.
        return plan

    def apply(self, raw, generation):
        self.stop()
        try:
            pc.require(pc.decode(raw)["generation"] == generation)
            plan = self.stage(render(raw))
            pc.require(self.device == "wlan0" and self.ap_supported is True and
                       self.ipv4_forward is False and self.ipv6_forward is False and
                       self.bridged is False)
            # Reject any additional directive or changed value before staging.
            pc.require(plan == render(raw))
            for stage in ("address", "dhcp", "hostapd", "health"):
                if stage == self.fail_at:
                    raise OSError()
                self.services.append(stage)
            self.online = True
        except Exception:
            self.stop()
            raise pc.Refused("Radio unavailable.") from None
