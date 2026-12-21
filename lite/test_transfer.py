"""SSH over a private socket pair. No TCP port, accounts or persistent keys."""
import hashlib
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import threading
import unittest

import paramiko
from receive import fetch
from test import binary, press


class OnlyExport(paramiko.ServerInterface):
    def __init__(self, key):
        self.key = key
        self.request = threading.Event()

    def get_allowed_auths(self, username):
        return "publickey"

    def check_auth_publickey(self, username, key):
        if username == "photo" and key.asbytes() == self.key.asbytes():
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_channel_request(self, kind, chanid):
        if kind == "session":
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_exec_request(self, channel, command):
        if command != b"export":
            return False
        self.request.set()
        return True


class Transfer(unittest.TestCase):
    def test_shutter_to_pc(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            photos.mkdir()
            subprocess.run([binary,"mock",photos], input=press, check=True)
            original = photos/"00000001.jpg"
            digest = hashlib.sha256(original.read_bytes()).digest()
            # A second process starts without a shutter event.
            subprocess.run([binary,"mock",photos], input=b"", check=True)
            server_key = paramiko.RSAKey.generate(2048)
            subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",root/"identity"],check=True)
            client_key = paramiko.Ed25519Key.from_private_key_file(str(root/"identity"))
            known = root/"known"
            known.write_text("test.invalid ssh-rsa "+server_key.get_base64()+"\n")
            for reject in [False, True]:
                a,b = socket.socketpair()
                server = paramiko.Transport(a)
                server.add_server_key(server_key)
                auth = OnlyExport(client_key)

                def serve():
                    server.start_server(server=auth)
                    ch = server.accept(5)
                    if ch and auth.request.wait(5):
                        data = subprocess.check_output([binary,"export",photos])
                        ch.sendall(data)
                        ch.send_exit_status(int(reject))
                        ch.shutdown_write()
                        ch.close()

                worker = threading.Thread(target=serve, daemon=True)
                worker.start()
                dest = root / ("failed.jpg" if reject else "copy.jpg")
                try:
                    if reject:
                        with self.assertRaises(IOError):
                            fetch("test.invalid", known, root/"identity", dest, b)
                        self.assertFalse(dest.exists())
                    else:
                        fetch("test.invalid", known, root/"identity", dest, b)
                        self.assertEqual(hashlib.sha256(dest.read_bytes()).digest(),digest)
                finally:
                    server.close()
                    worker.join(6)
                    a.close()
                    b.close()


if __name__ == "__main__":
    unittest.main()
