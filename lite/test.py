import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from PIL import Image
from receive import receive

press = b"0 0 0 0\n30 0 0 0\n50 1 0 0\n80 1 0 0\n"
binary = os.environ.get("LITECAM", "build/litecam")


class Capture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def call(self, data=press, mode="mock", fault=None, code=0):
        cmd = ["build/fault" if fault else binary, mode, self.dir]
        r = subprocess.run(cmd, input=data, capture_output=True, timeout=15,
                           env=dict(os.environ, TEST_FAULT=fault or ""))
        self.assertEqual(r.returncode, code, r.stderr)
        return r.stdout

    def test_hold_bounce_restart(self):
        self.call(b"0 1 1 0\n3000 1 1 0\n3010 0 0 0\n3040 0 0 0\n"
                  b"3050 1 0 0\n3060 0 0 0\n3090 1 0 0\n3120 1 0 0\n3200 1 0 0\n")
        first = self.dir/"00000001.jpg"
        before = first.read_bytes()
        self.call()
        self.assertEqual(len(list(self.dir.glob("*.jpg"))), 2)
        self.assertEqual(first.read_bytes(), before)
        with Image.open(first) as im:
            self.assertEqual(im.size, (2592, 1944))
            for i, rgb in enumerate([(0,0,0),(255,0,0),(0,255,0),(0,0,255),(255,255,255)]):
                self.assertLess(max(abs(a-b) for a,b in zip(im.getpixel((250+510*i,900)),rgb)), 6)

    def test_stop(self):
        self.assertNotIn(b"shutdown", self.call(press+b"100 1 1 0\n2099 1 1 0\n"))
        out = self.call(press+b"100 1 1 0\n2100 1 1 0\n")
        self.assertEqual(out.splitlines()[-4:], [b"saved", b"stop intake",
                         b"directory synced", b"shutdown requested (mock)"])
        self.assertNotIn(b"saved", self.call(b"0 0 0 1\n"+press))
        self.call(b"21 0 0 0\n20 0 0 0\n", code=1)

    @unittest.skipIf("LITECAM" in os.environ, "host-only faults")
    def test_failures(self):
        for fault in ["full", "io", "interrupt"]:
            self.assertNotIn(b"saved",self.call(fault=fault, code=9 if fault=="interrupt" else 1))
            self.call(mode="export", code=1)
        self.assertEqual(len(list(self.dir.glob(".pending-*"))),1)
        self.assertNotIn(b"saved",self.call(fault="dir",code=3))
        self.call()
        self.assertEqual(len(list(self.dir.glob("*.jpg"))),2)

    @unittest.skipIf("LITECAM" in os.environ, "host-only faults")
    def test_termination_during_write(self):
        result = self.call(press+b"100 0 0 0\n150 0 0 0\n200 1 0 0\n255 1 0 0\n",fault="term")
        self.assertEqual(result.splitlines()[-4:], [b"saved", b"stop intake",
                         b"directory synced", b"shutdown requested (mock)"])
        self.assertEqual(len(list(self.dir.glob("*.jpg"))),1)

    @unittest.skipIf("LITECAM" in os.environ, "host-only faults")
    def test_warn_while_saving(self):
        out = self.call(press+b"100 0 0 0\n140 0 0 0\n160 1 0 0\n210 1 0 0\n", fault="warn")
        self.assertEqual(out.splitlines()[1:], [b"warning during write", b"saved",
                         b"stop intake", b"directory synced", b"shutdown requested (mock)"])
        self.assertEqual(len(list(self.dir.glob("*.jpg"))),1)

    @unittest.skipIf("LITECAM" in os.environ, "host-only mount fixtures")
    def test_mount(self):
        good = "7 1 179:13 / /userdata rw,nodev - ext4 /dev/mmcblk1p5 rw\n"
        for line in [good, "", good*2, good.replace("rw","ro"),
                     good.replace("p5","p6"), good.replace("ext4","tmpfs"),
                     good.replace("179:13","179:12"), good.replace("/ /","/sub /"),
                     good+good.replace("/userdata","/userdata/photos")]:
            r = subprocess.run(["build/mount-test"],input=line.encode())
            self.assertEqual(r.returncode, 0 if line==good else 1)

    def test_nv12(self):
        self.call(b"short","nv12",code=1)
        self.assertFalse(list(self.dir.iterdir()))
        n = 2592*1944
        self.call(b"\x10"*n + b"\x80"*(n//2),"nv12")
        with Image.open(io.BytesIO(self.call(mode="export"))) as im:
            self.assertEqual(im.getpixel((100,100)), (0,0,0))

    def test_copy(self):
        self.call()
        data = self.call(mode="export")
        dest = self.dir/"pc.jpg"
        with self.assertRaises(OSError):
            receive(io.BytesIO(data[:len(data)//2]),dest)
        self.assertFalse(dest.exists())
        receive(io.BytesIO(data),dest)
        self.assertEqual(dest.read_bytes(),(self.dir/"00000001.jpg").read_bytes())
        with self.assertRaises(FileExistsError):
            receive(io.BytesIO(data),dest)
        (self.dir/"00000002.jpg").symlink_to(dest)
        self.call(mode="export",code=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
