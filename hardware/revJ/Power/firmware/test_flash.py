"""オフライン試験。実機やシリアルポートにはアクセスしない。"""
import ast
from pathlib import Path
import subprocess
import sys
import unittest

from intelhex import IntelHex
from flash import IMAGE, check, choose


def simulate(signature, verified):
    # 実機 API を受け取らず、原本の処理順だけを文字列で再現する。
    events = ["read_device_id"]
    if signature == 0x1E9227:
        events.extend(["erase", "write", "verify"])
        if verified:
            events.append("success")
    return events


class Tests(unittest.TestCase):
    port = (0x10C4, 0xEA60)
    script = Path(__file__).with_name("flash.py")

    def test_no_device_dependencies(self):
        tree = ast.parse(self.script.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertEqual([item.name for item in node.names], ["hashlib"])
            if isinstance(node, ast.ImportFrom):
                self.assertEqual(node.module, "pathlib")
            if isinstance(node, ast.Call):
                self.assertIn(ast.unparse(node.func), {
                    "SystemExit", "Path", "Path(__file__).with_name", "hashlib.sha256",
                    "hashlib.sha256(data).hexdigest", "ValueError", "set", "len", "new.pop",
                })

    def test_cli_stops_even_with_valid_hex(self):
        self.assertTrue(IMAGE.is_file())
        for args in ([], ["--force", "COM2"]):
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-X", "utf8", self.script, *args],
                capture_output=True, encoding="utf-8", timeout=5,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("実機接続・消去・書き込みは無効", result.stderr)
            self.assertIn("CHECKS.md", result.stderr)

    def test_existing(self):
        self.assertIsNone(choose({"COM2": self.port}, {"COM2": self.port}))

    def test_detect(self):
        self.assertEqual(choose({}, {"COM2": self.port}), "COM2")

    def test_old_adapter(self):
        self.assertRaises(ValueError, choose, {}, {"COM2": (0x1A86, 0x7523)})

    def test_unknown(self):
        self.assertRaises(ValueError, choose, {}, {"COM2": (0, 0)})

    def test_duplicate(self):
        self.assertRaises(ValueError, choose, {}, {"COM2": self.port, "COM3": self.port})

    def test_hex(self):
        check(IMAGE.read_bytes())
        self.assertEqual(IntelHex(str(IMAGE)).segments(), [(0, 970)])
        self.assertRaises(ValueError, check, b"bad")

    def test_wrong_part(self):
        self.assertEqual(simulate(0, True), ["read_device_id"])

    def test_program_model(self):
        self.assertEqual(simulate(0x1E9227, True),
                         ["read_device_id", "erase", "write", "verify", "success"])

    def test_verify_failure(self):
        self.assertNotIn("success", simulate(0x1E9227, False))


if __name__ == "__main__":
    unittest.main()
