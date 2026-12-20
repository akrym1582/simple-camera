import io
from pathlib import Path
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from tools import setup_camera as pc
from .mock import Camera, ORIGIN

STATUS = "/api/pair/status"
PAIR = "/api/pair"
LIST = "/api/photos"
FILE = LIST + "/sample/file"
THUMB = LIST + "/sample/thumb"
EXPORT = "/api/export"


class Fixture(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        boot = self.root / "boot"
        boot.mkdir()
        (boot / "KIDSCAM.VER").write_bytes(pc.MARKER)
        (boot / "config.txt").write_bytes(b"kernel=Image\narm_64bit=1\n")
        (boot / "Image").write_bytes(bytes(56) + b"ARM\x64")
        (boot / "bcm2710-rpi-zero-2-w.dtb").write_bytes(b"\xd0\x0d\xfe\xed")
        self.source = boot / pc.CONFIG
        self.active = self.root / "trusted/device.json"
        self.ms = 0
        self.camera = Camera(self.root, lambda: self.ms)

    def start(self):
        pc.apply("provision", self.source.parent, self.root / "one")
        self.assertTrue(self.camera.boot())
        self.assertFalse(self.source.exists())
        self.assertEqual(self.active.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.active.parent.stat().st_mode & 0o777, 0o700)
        return self.camera.app.test_client()

    def closed(self):
        self.assertFalse(self.camera.boot())
        self.assertFalse(self.camera.enabled)
        self.assertEqual(self.camera.shutter(self.ms), "captured")


class GatewayTests(Fixture):
    def test_bad_input(self):
        self.closed()
        for raw in (b"bad", b"{}", b"x" * 4097, pc.encode(pc.fresh(pc.encode(pc.fresh(None))))):
            self.source.write_bytes(raw)
            self.closed()
            self.assertTrue(self.source.exists())
        self.source.unlink()
        self.start()
        raw = self.active.read_bytes()
        for candidate in (raw, pc.encode(pc.fresh(None)), pc.encode(pc.fresh(pc.encode(pc.fresh(None)))),
                          pc.encode(dict(pc.fresh(raw), previous="0" * 64)), b""):
            self.source.write_bytes(candidate)
            self.closed()
            self.assertTrue(self.active.read_bytes() == raw and self.source.exists())
        self.source.unlink()
        self.active.write_bytes(b"broken")
        self.closed()

    def test_storage_and_random_failure(self):
        self.source.write_bytes(pc.encode(pc.fresh(None)))
        for target in ("secrets.token_bytes", "gateway.importer.os.replace"):
            with patch(target, side_effect=OSError):
                self.closed()
            self.assertTrue(self.source.exists() and not self.active.exists())
        self.assertTrue(self.camera.boot())
        with patch("secrets.token_urlsafe", side_effect=OSError):
            self.assertEqual(self.get(self.camera.app.test_client(), STATUS).status_code, 503)
        self.assertFalse(self.camera.enabled)
        self.assertEqual(self.camera.shutter(0), "captured")

    def test_commit_failure_and_offline_shutter(self):
        self.start()
        old = self.active.read_bytes()
        pc.apply("rotate", self.source.parent, self.root / "two", self.root / "one")
        stalled, release = Event(), Event()
        from .importer import replace

        def fail_active(path, raw):
            if path == self.active:
                stalled.set()
                release.wait(5)
                raise OSError()
            replace(path, raw)

        with patch("gateway.importer.replace", side_effect=fail_active), ThreadPoolExecutor() as pool:
            boot = pool.submit(self.camera.boot)
            try:
                self.assertTrue(stalled.wait(2))
                self.assertEqual(pool.submit(self.camera.shutter, 0).result(timeout=1), "captured")
            finally:
                release.set()
            self.assertFalse(boot.result())
        self.assertTrue(self.active.read_bytes() == old and self.source.exists())
        self.assertTrue(self.camera.boot())
        self.assertEqual(self.camera.generation, 2)

    def test_revoke_before_cleanup(self):
        self.start()
        pc.apply("rotate", self.source.parent, self.root / "two", self.root / "one")
        revoke = self.camera.revoke

        def fail_generation(generation):
            if generation == 2:
                raise OSError()
            revoke(generation)

        with patch.object(self.camera, "revoke", side_effect=fail_generation):
            self.closed()
        self.assertTrue(self.active.read_bytes() == self.source.read_bytes())
        self.assertTrue(self.camera.boot())
        self.assertFalse(self.source.exists())

    def test_recovery(self):
        self.start()
        old = self.active.read_bytes()
        pc.apply("rotate", self.source.parent, self.root / "two", self.root / "one")
        new = self.source.read_bytes()
        with patch.object(Path, "unlink", side_effect=OSError):
            self.closed()
        self.assertTrue(self.active.read_bytes() == new and self.source.exists())
        self.assertTrue(self.camera.boot())
        self.assertEqual(self.camera.generation, 2)
        self.assertFalse(self.source.exists())
        self.assertTrue(self.camera.boot())
        for replay in (old, new):
            self.source.write_bytes(replay)
            self.closed()

    def get(self, client, path):
        return client.get(path, base_url=ORIGIN)

    def post(self, client, path, ids=None):
        csrf = self.get(client, STATUS).json["csrf"]
        return client.post(path, base_url=ORIGIN, json={"ids": ids or ["sample"]},
                           headers={"Origin": ORIGIN, "X-CSRF-Token": csrf})

    def denied(self, client):
        for path in (LIST, FILE, THUMB, EXPORT):
            r = self.post(client, path) if path == EXPORT else self.get(client, path)
            self.assertEqual(r.status_code, 401)
            self.assertNotIn(b"sample", r.data)
            self.assertEqual(r.headers["Cache-Control"], "no-store")

    def approve(self, client):
        self.assertEqual(self.post(client, PAIR).status_code, 202)
        self.ms += 2000
        self.assertEqual(self.camera.shutter(self.ms - 2000), "approved")
        self.assertEqual(self.get(client, STATUS).json["state"], "registered")

    def test_session_and_rotation(self):
        a = self.start()
        b = self.camera.app.test_client()
        self.denied(a)
        self.assertEqual(self.post(a, PAIR).status_code, 202)
        self.assertEqual(self.post(b, PAIR).status_code, 409)
        self.denied(a)
        self.ms = 1999
        self.assertEqual(self.camera.shutter(0), "captured")
        self.ms = 4200
        self.assertEqual(self.camera.shutter(2200), "approved")
        self.assertEqual(self.camera.captures, 1)
        self.denied(b)
        response = self.get(a, STATUS)
        self.assertEqual(response.json["state"], "registered")
        cookie = response.headers["Set-Cookie"]
        self.assertTrue("HttpOnly" in cookie and "SameSite=Strict" in cookie)
        self.assertEqual(self.get(a, LIST).json["photos"], [{"id": "sample"}])
        original = self.get(a, FILE).data
        self.assertEqual(Image.open(io.BytesIO(original)).size, (32, 16))
        self.assertEqual(Image.open(io.BytesIO(self.get(a, THUMB).data)).size, (8, 4))
        with ZipFile(io.BytesIO(self.post(a, EXPORT).data)) as archive:
            self.assertEqual(archive.read("sample.jpg"), original)
        self.assertEqual(self.post(a, EXPORT, ["../"]).status_code, 400)
        self.denied(b)
        self.assertEqual(self.post(b, PAIR).status_code, 429)
        saved = a.get_cookie("session", domain="192.168.4.1")
        pc.apply("rotate", self.source.parent, self.root / "two", self.root / "one")
        self.assertTrue(self.camera.boot())
        self.assertEqual(self.get(a, LIST).status_code, 503)
        c = self.camera.app.test_client()
        c.set_cookie("session", saved.value, domain="192.168.4.1")
        self.denied(c)
        self.approve(c)
        self.assertEqual(self.get(c, LIST).status_code, 200)

    def test_expiration_and_generation(self):
        a = self.start()
        self.ms = 1000
        self.assertEqual(self.post(a, PAIR).status_code, 202)
        self.ms = 3000
        self.assertEqual(self.camera.shutter(999), "captured")
        self.ms = 31000
        self.assertEqual(self.camera.shutter(28000), "captured")
        self.denied(a)
        self.approve(a)
        self.camera.generation += 1
        self.denied(a)
        self.camera.generation -= 1
        self.ms += 900000
        self.denied(a)

    def test_origin_and_csrf(self):
        a = self.start()
        self.assertEqual(a.get(STATUS).status_code, 403)
        self.assertEqual(a.post(PAIR, base_url=ORIGIN).status_code, 403)
        self.approve(a)
        for headers in ({"Origin": ORIGIN}, {"Origin": "http://other",
                        "X-CSRF-Token": self.get(a, STATUS).json["csrf"]}):
            self.assertEqual(a.post(EXPORT, base_url=ORIGIN, headers=headers).status_code, 403)
        self.assertEqual(a.get(FILE, base_url=ORIGIN, headers={"Origin": "http://other"}).status_code, 403)
