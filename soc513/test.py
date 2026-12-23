"""PC only. No camera, USB or card access."""
import fcntl
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from PIL import Image, ImageChops

app = shlex.split(os.environ.get("CAMERA", "build/camera"))
W, H = 2304, 1296


def fixture():
    # BT.601 limited-range red, gray and blue. A white line marks the left margin.
    y = bytearray((bytes([81])*768 + bytes([126])*768 + bytes([41])*768)*H)
    for i in range(H):
        y[i*W+192:i*W+208] = bytes([235])*16
    uv = (bytes([90,240])*384 + bytes([128,128])*384 + bytes([240,110])*384)*(H//2)
    return y + uv


class Photos(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = self.root/'input.nv12'
        self.raw.write_bytes(fixture())
        self.first = self.root/'IMG00000001.JPG'

    def call(self, *args, mode="fixture", code=0, fault=""):
        p = subprocess.run([*app,mode,self.root,*args],capture_output=True,timeout=30,
                           env=dict(os.environ,SOC_TEST=fault))
        self.assertEqual(p.returncode,code,p.stderr[:300])
        return p.stdout

    def test_color_geometry(self):
        self.call(self.raw)
        self.call(self.raw,"-0.10")
        with Image.open(self.first) as a, Image.open(self.root/'IMG00000002.JPG') as b:
            for img in (a,b):
                img.load()
                self.assertEqual((img.format,img.size),("JPEG",(W,H)))
                for x,expected in [(400,(255,0,0)),(1152,(128,128,128)),(1900,(0,0,255))]:
                    self.assertLess(max(abs(u-v) for u,v in zip(img.getpixel((x,648)),expected)),7)
            self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
            def line(img):
                return max(range(300),key=lambda x:img.getpixel((x,648))[1])
            self.assertTrue(192<=line(a)<208)
            self.assertTrue(90<line(b)<170)

    def test_bad_input(self):
        for k in ("nan","inf","1","-0.21","0.1x"):
            self.call(self.raw,k,code=2)
        self.raw.write_bytes(b"x")
        self.call(self.raw,code=1)
        self.assertFalse(self.first.exists())

    def test_export(self):
        self.call(self.raw)
        original=self.first.read_bytes()
        self.call(self.raw)
        self.assertTrue((self.root/"IMG00000002.JPG").exists())
        self.assertEqual(self.call(self.first.name,mode="export"),original)
        self.call("../"+self.first.name,mode="export",code=2)
        (self.root/"IMG00000003.JPG").symlink_to(self.first)
        self.call("IMG00000003.JPG",mode="export",code=1)
        fd=os.open(self.root,os.O_RDONLY)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            self.call(self.raw,code=4)
            self.call(self.first.name,mode="export",code=4)
        finally:
            os.close(fd)

    @unittest.skipIf("CAMERA" in os.environ,"host-only injection")
    def test_loss(self):
        self.call(self.raw,fault="full",code=1)
        self.call(self.raw,fault="mid",code=9)
        self.assertTrue((self.root/".soc513.pending").exists())
        self.call(self.raw,fault="cut",code=9)
        self.assertFalse(self.first.exists())
        self.call(self.raw,fault="published",code=9)
        saved=self.first.read_bytes()
        self.call(self.raw,fault="sync",code=3)
        self.call(self.raw)
        self.assertEqual(saved,self.first.read_bytes())
        self.assertFalse((self.root/".soc513.pending").exists())
        for i in range(1,4):
            with Image.open(self.root/f"IMG{i:08}.JPG") as img:
                img.load()


if __name__ == "__main__":
    unittest.main(verbosity=2)
