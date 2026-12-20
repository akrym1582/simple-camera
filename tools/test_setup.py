"""All generated settings and QR images stay inside TemporaryDirectory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import zxingcpp
import setup_camera as setup


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.boot = self.volume("boot")
        self.out = self.root / "private"

    def volume(self, name):
        folder = self.root / name
        folder.mkdir()
        (folder / "KIDSCAM.VER").write_bytes(setup.MARKER)
        (folder / "config.txt").write_bytes(b"kernel=Image\narm_64bit=1\n")
        (folder / "Image").write_bytes(bytes(56) + b"ARM\x64")
        (folder / "bcm2710-rpi-zero-2-w.dtb").write_bytes(b"\xd0\x0d\xfe\xed")
        return folder

    def cli(self, command, *, out=None, boot=None, previous=None, success=True):
        out = out or self.out
        boot = boot or self.boot
        cmd = [sys.executable, setup.__file__, command, "--out", out]
        if command != "label":
            cmd.extend(["--mock", "--boot", boot])
        if previous is not None:
            cmd.extend(["--previous", previous])
        result = subprocess.run(cmd, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0 if success else 1)
        output = result.stdout + result.stderr
        self.assertTrue(b"Traceback" not in output and b"KidsCam-" not in output)
        if success and (out / "device.json").exists():
            data = setup.private_copy(out)
            self.assertTrue(all(data[k].encode() not in output for k in ("key", "ssid")))
        return output

    def test_marker_and_drive(self):
        marker = self.boot / "KIDSCAM.VER"
        source = Path(setup.__file__).resolve().parents[1] / "external/board/kidscam/KIDSCAM.VER"
        self.assertTrue(source.read_bytes() == setup.MARKER)
        marker.unlink()
        self.cli("provision", success=False)
        marker.write_bytes(b"KidsCamera Zero 2 W\nsetup-format=2\n")
        self.cli("provision", success=False)
        marker.write_bytes(setup.MARKER)
        (self.boot / "Image").write_bytes(b"wrong")
        self.cli("provision", success=False)
        self.assertFalse(self.out.exists())
        self.assertTrue(setup.drive_root("E:\\"))
        for value in ("E:", "E:boot", "E:/subfolder", r"\\server\folder", r"\\.\PhysicalDrive0"):
            self.assertFalse(setup.drive_root(value))
        self.cli("provision", out=self.boot / "private", success=False)
        self.cli("provision", boot=Path("relative"), success=False)

    def test_two_devices_reprint_rotate(self):
        self.cli("provision")
        active = self.boot / setup.CONFIG
        raw = active.read_bytes()
        original = setup.decode(raw)
        self.assertTrue(raw == (self.out / "device.json").read_bytes())
        self.assertTrue((self.out / "camera-label.pdf").read_bytes().startswith(b"%PDF"))
        if os.name != "nt":
            self.assertEqual(self.out.stat().st_mode & 0o077, 0)
            self.assertEqual((self.out / "device.json").stat().st_mode & 0o077, 0)
        other = self.volume("other")
        self.cli("provision", boot=other, out=self.root / "other-pc")
        second = setup.decode((other / setup.CONFIG).read_bytes())
        self.assertTrue(all(original[k] != second[k] for k in ("key", "ssid", "device")))
        self.cli("provision", out=self.root / "duplicate", success=False)
        self.assertTrue(active.read_bytes() == raw)
        old_png = (self.out / "wifi-qr.png").read_bytes()
        (self.out / "wifi-qr.png").unlink()
        self.cli("label")
        self.assertTrue(old_png == (self.out / "wifi-qr.png").read_bytes())
        new = self.root / "new"
        self.cli("rotate", previous=self.out, out=new, success=False)
        self.assertTrue(active.read_bytes() == raw and not new.exists())
        active.unlink()  # Simulate the camera consuming the initial handoff.
        self.cli("resume", success=False)
        self.cli("rotate", out=new, success=False)
        self.cli("rotate", previous=self.out, out=new)
        updated = setup.decode(active.read_bytes())
        self.assertTrue(original["device"] == updated["device"] and updated["generation"] == 2)
        self.assertTrue(original["key"] != updated["key"] and original["ssid"] != updated["ssid"])
        self.assertTrue(updated["revoke_all"] and updated["previous"] == setup.digest(raw))
        self.cli("resume", success=False)
        self.cli("resume", out=new)
        self.cli("rotate", previous=new, out=self.root / "third", success=False)
        self.assertTrue(setup.decode(active.read_bytes()) == updated)
        active.unlink()
        self.cli("resume", previous=self.out, out=new, success=False)
        self.cli("rotate", previous=new, out=self.root / "third")
        self.assertEqual(setup.decode(active.read_bytes())["generation"], 3)

    def test_fixture_qr(self):
        # Test-only fictitious payload, never passed to the provisioning command.
        fake = {"ssid": "Demo-QR", "key": "fictional-label-only"}
        setup.labels(self.root, fake)
        for name, expected in (("wifi-qr.png", "WIFI:T:WPA;S:Demo-QR;P:fictional-label-only;;"),
                               ("camera-qr.png", setup.ADDRESS)):
            with Image.open(self.root / name) as image:
                result = zxingcpp.read_barcode(image)
                self.assertTrue(result is not None and result.text == expected)
                self.assertEqual(image.crop((0, 0, 40, image.height)).getextrema(),
                                 ((255, 255),) * 3)

    def test_damage_and_links(self):
        self.cli("provision")
        active = self.boot / setup.CONFIG
        raw = active.read_bytes()
        bad = setup.decode(raw)
        bad["key"] = "invalid"
        for blob in (raw[:-10], b"", setup.encode(bad), raw.replace(b"KidsCam-", b"OtherCam-")):
            active.write_bytes(blob)
            self.cli("rotate", out=self.root / "new", success=False)
            self.cli("provision", out=self.root / "new", success=False)
            self.assertTrue(active.read_bytes() == blob)
        if os.name != "nt":
            active.unlink()
            active.symlink_to(self.out / "device.json")
            self.cli("rotate", out=self.root / "new", success=False)
            self.assertTrue((self.out / "device.json").read_bytes() == raw)
        (self.out / "device.json").write_bytes(b"broken")
        self.cli("label", success=False)

    def test_interrupted_publication(self):
        real = setup.write_new

        def partial(path, raw, **kwargs):
            if path.parent == self.boot:
                real(path, raw[:23], **kwargs)
                raise OSError()
            real(path, raw, **kwargs)

        for command, out in (("provision", self.out), ("rotate", self.root / "next")):
            active = self.boot / setup.CONFIG
            previous = self.out if command == "rotate" else None
            if previous:
                active.unlink()
            with patch.object(setup, "write_new", partial), self.assertRaises(OSError):
                setup.apply(command, self.boot, out, previous)
            self.assertFalse(active.exists())
            self.cli(command, previous=previous, out=self.root / "other", success=False)
            self.cli("resume", previous=previous, out=out)
            self.assertTrue(active.read_bytes() == (out / "device.json").read_bytes())
            self.assertFalse(list(self.boot.glob("KC-*")))
            self.cli("resume", previous=previous, out=out)

    def test_race_and_post_rename_recovery(self):
        temp, active = self.boot / "source", self.boot / "target"
        temp.write_bytes(b"new")
        active.write_bytes(b"existing")
        with self.assertRaises(OSError):
            setup.publish_first(temp, active)
        self.assertTrue(active.read_bytes() == b"existing")

        def fail_after_commit(folder):
            if folder == self.boot and (folder / setup.CONFIG).exists():
                raise OSError()

        with patch.object(setup, "sync_directory", fail_after_commit), self.assertRaises(OSError):
            setup.apply("provision", self.boot, self.out)
        before = (self.boot / setup.CONFIG).read_bytes()
        self.cli("resume")
        self.assertTrue(before == (self.boot / setup.CONFIG).read_bytes())

    def test_private_output_and_stale_transaction(self):
        git = self.root / "repository" / ".git"
        git.mkdir(parents=True)
        (git / "HEAD").write_text("ref: refs/heads/main")
        self.cli("provision", out=git.parent / "private", success=False)
        self.assertFalse((self.boot / setup.CONFIG).exists())
        self.cli("provision")
        next_out = self.root / "next"
        (self.boot / setup.CONFIG).unlink()
        with patch.object(setup, "publish_first", side_effect=OSError()), self.assertRaises(OSError):
            setup.apply("rotate", self.boot, next_out, self.out)
        self.assertFalse((next_out / "handoff.pending").exists())
        self.cli("resume", success=False)
        self.cli("resume", out=next_out, previous=self.out)
        self.assertTrue((self.boot / setup.CONFIG).read_bytes() ==
                        (next_out / "device.json").read_bytes())

    def test_labels_failed_before_fat_staging(self):
        other = self.root / "unrelated"
        self.cli("provision", boot=self.volume("other"), out=other)
        active = self.boot / setup.CONFIG
        for command, out, previous in (("provision", self.out, None),
                                       ("rotate", self.root / "next", self.out)):
            with patch.object(setup, "labels", side_effect=OSError()), self.assertRaises(OSError):
                setup.apply(command, self.boot, out, previous)
            raw = (out / "device.json").read_bytes()
            self.assertFalse(active.exists() or list(self.boot.glob("KC-*")))
            self.cli("label", out=out)
            self.assertTrue((out / "wifi-qr.png").exists() and (out / "handoff.pending").exists())
            self.cli("resume", out=out, previous=other, success=False)
            self.cli("rotate", previous=out, out=self.root / "premature", success=False)
            if previous:
                self.cli("resume", out=out, success=False)
            self.assertFalse(active.exists())
            self.cli("resume", out=out, previous=previous)
            self.assertTrue(active.read_bytes() == raw)
            self.assertFalse((out / "handoff.pending").exists())
            active.unlink()
            self.cli("resume", out=out, previous=previous, success=False)
            self.assertFalse(active.exists())

    def test_pre_stage_receipt_and_existing_handoff(self):
        with patch.object(setup, "labels", side_effect=OSError()), self.assertRaises(OSError):
            setup.apply("provision", self.boot, self.out)
        target = self.boot / setup.CONFIG
        competing = setup.encode(setup.fresh(None))
        target.write_bytes(competing)
        self.cli("resume", success=False)
        self.assertTrue(target.read_bytes() == competing)
        target.unlink()
        (self.out / "handoff.pending").write_bytes(b"broken")
        self.cli("resume", success=False)
        self.assertFalse(target.exists())
        # Documented fallback only for a known blank, never-imported fixture.
        self.cli("provision", out=self.root / "replacement")
        self.assertTrue(target.exists())

    def test_device_transition_contract(self):
        first = setup.encode(setup.fresh(None))
        unrelated = setup.encode(setup.fresh(None))
        second = setup.encode(setup.fresh(first))
        third = setup.encode(setup.fresh(second))
        setup.validate_transition(None, first)
        setup.validate_transition(first, second)
        setup.validate_transition(second, third)
        for current, candidate in ((None, second), (first, first), (second, first),
                                   (first, third), (second, second), (unrelated, second)):
            with self.assertRaises(setup.Refused):
                setup.validate_transition(current, candidate)
        # Recompute the outer checksum: it alone cannot authorize a transition.
        for field, value in (("device", setup.decode(unrelated)["device"]),
                             ("previous", setup.digest(unrelated)), ("generation", 3),
                             ("revoke_all", False), ("key", setup.decode(first)["key"])):
            changed = setup.decode(second)
            changed[field] = value
            with self.assertRaises(setup.Refused):
                setup.validate_transition(first, setup.encode(changed))

    def test_concurrent_writer_and_wrong_output(self):
        with (self.boot / "KIDSCAM.VER").open("r+b") as stream:
            setup.lock_marker(stream)
            self.cli("provision", success=False)
        self.assertFalse(self.out.exists())
        self.cli("provision", out=self.boot / "not-private", success=False)
        self.assertFalse((self.boot / setup.CONFIG).exists())
        self.out.mkdir()
        self.cli("provision", success=False)
        self.assertFalse((self.boot / setup.CONFIG).exists())

    def test_no_publication_on_random_failure(self):
        with patch.object(setup.secrets, "token_hex", side_effect=OSError()), self.assertRaises(OSError):
            setup.apply("provision", self.boot, self.out)
        self.assertFalse(self.out.exists() or (self.boot / setup.CONFIG).exists())


if __name__ == "__main__":
    unittest.main()
