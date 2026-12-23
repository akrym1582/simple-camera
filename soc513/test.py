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

    def run_keys(self,events,k="0",fault="",code=0):
        p=subprocess.run([*app,"run",self.root,self.raw,k],input=events.encode(),
                         capture_output=True,timeout=60,env=dict(os.environ,SOC_TEST=fault))
        self.assertEqual(p.returncode,code,p.stderr[:300])
        return p.stdout

    def test_transfer(self):
        self.call(self.raw)
        self.call("ro",mode="transfer",code=4)
        with subprocess.Popen([*app,"transfer",self.root,"fixture"],stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as proc:
            self.assertEqual(proc.stdout.readline(),b"READY\n")
            for _ in range(2):
                proc.stdin.write(b"IMG00000001.JPG\n")
                proc.stdin.flush()
                length=int(proc.stdout.readline())
                self.assertEqual(proc.stdout.read(length),self.first.read_bytes())
                self.call(self.raw,code=4)
            proc.stdin.write(b"../IMG00000001.JPG\n")
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=10),2)
            self.assertEqual(proc.stdout.read(),b"")
        self.call(self.raw)
        self.assertTrue((self.root/"IMG00000002.JPG").exists())

    def test_rear(self):
        # 開始時ホールド、モード、前の長押し、次、上面で撮影待ちに戻る。
        self.call(self.raw)
        self.raw.write_bytes(bytes([45])*(W*H)+bytes([128])*(W*H//2))
        self.call(self.raw)
        out=self.run_keys("0 2 0\n10 0 0\n20 2 0\n30 0 0\n40 4 0\n100 4 0\n110 0 0\n"
                          "120 8 0\n130 0 0\n140 1 0\n200 0 0\n250 1 0\n2250 1 0\n")
        n=320*240*2
        self.assertEqual(len(out),5*n)
        self.assertEqual(out[n:2*n],out[3*n:4*n])
        self.assertNotEqual(out[n:2*n],out[2*n:3*n])
        self.assertEqual(out[:n],out[4*n:])
        self.assertEqual(len(list(self.root.glob("*.JPG"))),2)

    def test_broken_gallery(self):
        n=320*240*2
        keys="0 0 0\n10 2 0\n20 0 0\n30 4 0\n40 0 0\n50 2 0\n60 0 1\n"
        out=self.run_keys(keys)
        self.assertEqual(out[n:3*n],bytes(2*n))
        self.call(self.raw)
        bad=self.root/"IMG00000002.JPG"
        bad.write_bytes(b"damaged")
        out=self.run_keys(keys)
        self.assertEqual(out[n+120*640:n+120*640+2],b"\xf8\0")
        self.assertNotEqual(out[2*n:3*n],bytes(n))
        self.assertEqual(bad.read_bytes(),b"damaged")

    def test_guards(self):
        # Wrong volume must fail before any media or camera call.
        self.call("auto",mode="run",code=1 if "CAMERA" in os.environ else 2)
        data=self.run_keys("0 0 0\n249 0 0\n250 0 0\n260 1 0\n2260 1 0\n")
        self.assertEqual(len(data),2*320*240*2)
        self.assertFalse(self.first.exists())

    def test_keys(self):
        # Held at boot, bounce, one short press, repeat during review, long press.
        out=self.run_keys("0 1 0\n3100 0 0\n3110 1 0\n3139 0 0\n3200 1 0\n3230 0 0\n"
                          "3300 1 0\n3400 0 0\n4230 0 0\n4300 1 0\n6300 0 0\n","-.1")
        n=320*240*2
        self.assertEqual(len(out),3*n)
        self.assertEqual(out[:n],out[2*n:])
        self.assertEqual(out[n+220*640+280:n+220*640+360],b'\xff'*80)
        self.assertEqual(out[:30*640],bytes(30*640))
        self.assertGreater(out[120*640+80],240)
        self.assertEqual(list(self.root.glob("*.JPG")),[self.first])
        with Image.open(self.first) as a:
            self.assertTrue(90<max(range(300),key=lambda x:a.getpixel((x,648))[1])<170)

    def test_export_inhibit(self):
        self.run_keys("0 0 0\n20 1 0\n80 0 1\n100 1 0\n200 0 0\n")
        self.run_keys("0 0 0\n20 1 0\n19 0 0\n")
        self.assertFalse(self.first.exists())
        self.call(self.raw)
        # A blocked reader keeps the directory lock until the transfer ends.
        self.first.write_bytes(self.first.read_bytes()+bytes(2**21))
        with subprocess.Popen([*app,"export",self.root,self.first.name],stdout=subprocess.PIPE) as proc:
            self.assertEqual(proc.stdout.read(2),b'\xff\xd8')
            self.run_keys("0 0 0\n",code=4)
            proc.stdout.close()
            self.assertNotEqual(proc.wait(timeout=10),0)

    def test_ram_boot(self):
        lcd=self.call("internal",mode="ram-check")
        self.assertEqual(len(lcd),3*320*240*2)
        with Image.open(self.first) as a:
            self.assertEqual(a.size,(W,H))
            self.assertEqual(a.getpixel((0,0)),(130,130,130))

    def test_full(self):
        raw=bytearray([76])*(W*H)+bytearray([85,255])*(W*H//4)
        raw[:W*100]=bytes(W*100)
        raw[W*H:W*H+W*50]=bytes([128])*(W*50)
        self.raw.write_bytes(raw)
        self.call(self.raw,mode="fixture-full")
        with Image.open(self.first) as a:
            self.assertLess(max(a.getpixel((100,50))),3)
            r,g,b=a.getpixel((100,200))
            self.assertTrue(r>249 and max(g,b)<5)

    @unittest.skipIf("CAMERA" in os.environ,"host-only injection")
    def test_review_failure(self):
        out=self.run_keys("0 0 0\n20 1 0\n100 0 0\n",fault="sync",code=3)
        self.assertEqual(len(out),320*240*2)
        self.assertTrue(self.first.exists())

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
