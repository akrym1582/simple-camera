"""Receive one committed photo via an authenticated, restricted SSH account."""
import argparse
import os
from pathlib import Path
import tempfile

from PIL import Image


def receive(stream, target):
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            while chunk := stream.read(65536):
                if f.tell() + len(chunk) > 16 * 1024 * 1024:
                    raise ValueError("oversized transfer")
                f.write(chunk)
            f.flush()
            os.fsync(f.fileno())
            with Image.open(tmp) as image:
                if image.format != "JPEG" or image.size != (2592, 1944):
                    raise ValueError("unexpected image")
                image.load()
            os.link(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)


def fetch(host, known, identity, target, sock=None):
    import paramiko

    with paramiko.SSHClient() as client:
        client.load_host_keys(str(known))
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        client.connect(host, username="photo", key_filename=str(identity), sock=sock,
                       allow_agent=False, look_for_keys=False, timeout=10,
                       banner_timeout=10, auth_timeout=10)
        _, output, _ = client.exec_command("export", timeout=15)
        # 出力が完全でも送信側が失敗した場合は公開しない。
        with tempfile.TemporaryFile() as spool:
            while data := output.read(65536):
                if spool.tell()+len(data) > 16*1024*1024:
                    raise ValueError("oversized transfer")
                spool.write(data)
            if output.channel.recv_exit_status() != 0:
                raise IOError("remote export failed")
            spool.seek(0)
            receive(spool, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("host")
    for field in ["known_hosts", "identity", "target"]:
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    fetch(args.host, args.known_hosts, args.identity, args.target)
