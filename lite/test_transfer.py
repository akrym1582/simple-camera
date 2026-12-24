"""Real SSH on a private socket pair. No TCP, system accounts or persistent keys."""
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
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.photos = cls.root / "photos"
        cls.photos.mkdir()
        subprocess.run([binary,"mock",cls.photos],input=press,check=True)
        cls.original = (cls.photos/"00000001.jpg").read_bytes()
        subprocess.run([binary,"mock",cls.photos],input=b"",check=True)
        for name in ("client","stranger"):
            subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",cls.root/name],
                           check=True)
        cls.client = paramiko.Ed25519Key.from_private_key_file(str(cls.root/"client"))
        cls.host = paramiko.RSAKey.generate(2048)
        (cls.root/"known").write_text("test.invalid ssh-rsa "+cls.host.get_base64()+"\n")

    def transfer(self, mode):
        dest = self.root / (mode+".jpg")
        a,b = socket.socketpair()
        server = paramiko.Transport(a)
        server.add_server_key(paramiko.RSAKey.generate(2048) if mode=="wrong" else self.host)
        auth = OnlyExport(self.client)
        errors = []

        def serve():
            try:
                server.start_server(server=auth)
                ch = server.accept(4)
                if ch and auth.request.wait(4):
                    data = subprocess.check_output([binary,"export",self.photos])
                    if mode=="cut":
                        ch.sendall(data[:len(data)//2])
                        ch.close()
                        return
                    ch.sendall(data)
                    ch.send_exit_status(int(mode=="failed"))
                    ch.shutdown_write()
                    ch.close()
            except (EOFError, OSError, paramiko.SSHException) as error:
                if mode not in ("wrong","stranger"):
                    errors.append(error)

        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        try:
            identity = self.root / ("stranger" if mode=="stranger" else "client")
            fetch("test.invalid",self.root/"known",identity,dest,b)
        finally:
            server.close()
            a.close()
            b.close()
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertFalse(errors)
            self.assertEqual(auth.request.is_set(),mode not in ("wrong","stranger"))
            self.assertEqual((self.photos/"00000001.jpg").read_bytes(),self.original)

    def test_shutter_to_pc(self):
        self.transfer("copy")
        self.assertEqual(hashlib.sha256((self.root/"copy.jpg").read_bytes()).digest(),
                         hashlib.sha256(self.original).digest())

    def rejected(self, mode, error):
        with self.assertRaises(error):
            self.transfer(mode)
        self.assertFalse((self.root/(mode+".jpg")).exists())

    def test_unregistered_key(self):
        self.rejected("stranger",paramiko.AuthenticationException)

    def test_wrong_host(self):
        self.rejected("wrong",paramiko.BadHostKeyException)

    def test_remote_error(self):
        self.rejected("failed",OSError)

    def test_disconnect(self):
        self.rejected("cut",OSError)

    def test_keep_existing(self):
        old = self.root/"existing.jpg"
        old.write_bytes(b"previous")
        with self.assertRaises(FileExistsError):
            self.transfer("existing")
        self.assertEqual(old.read_bytes(),b"previous")


if __name__ == "__main__":
    unittest.main(verbosity=2)
