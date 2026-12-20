"""Offline KidsCamera handoff. No disk imaging, networking or device import."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PureWindowsPath
import re
import secrets
import stat
import string
import sys
import tempfile

import qrcode
from PIL import Image, ImageDraw, ImageFont

MARKER = b"KidsCamera Zero 2 W\nsetup-format=1\n"
CONFIG = "KIDSCAM.JSON"
ADDRESS = "http://192.168.4.1/"
ALPHABET = string.ascii_letters + string.digits


class Refused(Exception):
    """Static messages only. Do not include input, paths or exception details."""


def require(ok, message="Invalid or damaged setup data."):
    if not ok:
        raise Refused(message)


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(data):
    return canonical({"config": data, "sha256": digest(canonical(data))}) + b"\n"


def decode(raw):
    data = json.loads(raw)["config"]
    require(type(data) is dict and set(data) == {
        "version", "device", "generation", "previous", "revoke_all", "ssid", "key"})
    require(type(data["version"]) is int and data["version"] == 1)
    generation = data["generation"]
    require(type(generation) is int and 1 <= generation <= 2**63 - 1)
    require(data["revoke_all"] is (generation > 1))
    require(re.fullmatch("[0-9a-f]{32}", data["device"]))
    require(re.fullmatch("KidsCam-[0-9a-f]{8}", data["ssid"]))
    require(re.fullmatch("[a-zA-Z0-9]{20}", data["key"]))
    if generation == 1:
        require(data["previous"] is None)
    else:
        require(re.fullmatch("[0-9a-f]{64}", data["previous"]))
    # Exact round trip also rejects duplicates, trailing data and unknown fields.
    require(secrets.compare_digest(raw, encode(data)))
    return data


def fresh(old):
    previous = decode(old) if old else None
    data = {
        "version": 1,
        "device": previous["device"] if previous else secrets.token_hex(16),
        "generation": previous["generation"] + 1 if previous else 1,
        "previous": digest(old) if previous else None,
        "revoke_all": bool(previous),
        "ssid": "KidsCam-" + secrets.token_hex(4),
        "key": "".join(secrets.choice(ALPHABET) for _ in range(20)),
    }
    if previous:
        require(data["key"] != previous["key"] and data["ssid"] != previous["ssid"])
    return decode(encode(data))


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
            not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Unexpected file type.")


def read_small(path):
    regular(path)
    with path.open("rb") as stream:
        raw = stream.read(4097)
    require(0 < len(raw) <= 4096)
    return raw


def local_path(path):
    require(path.is_absolute() and ".." not in path.parts, "Use absolute local paths.")
    if os.name == "nt":
        require(re.fullmatch("[A-Za-z]:", path.drive) and
                all(":" not in part and not part.endswith((" ", ".")) for part in path.parts[1:]),
                "Use a local drive path.")
    for part in (*path.parents, path):
        require(not part.is_symlink() and not part.is_junction(), "Links are not supported.")
    return path.resolve()


def drive_root(path):
    p = PureWindowsPath(path)
    return p.is_absolute() and len(p.parts) == 1 and bool(re.fullmatch("[A-Za-z]:", p.drive))


def check_boot(boot, mock):
    require(os.name == "nt" or sys.platform.startswith("linux"), "Unsupported platform.")
    if mock:
        require(Path(tempfile.gettempdir()).resolve() in boot.parents, "Mock boot must be temporary.")
    elif os.name == "nt":
        require(drive_root(boot), "Specify the root of the boot drive.")
    else:
        require(boot.is_mount() and boot != Path("/"), "Specify the mounted boot volume.")
    require(read_small(boot / "KIDSCAM.VER") == MARKER, "Wrong product or setup version.")
    config = read_small(boot / "config.txt").splitlines()
    require(b"kernel=Image" in config and b"arm_64bit=1" in config, "Wrong boot files.")
    for filename, offset, magic in (("Image", 56, b"ARM\x64"),
                                    ("bcm2710-rpi-zero-2-w.dtb", 0, b"\xd0\x0d\xfe\xed")):
        path = boot / filename
        regular(path)
        with path.open("rb") as stream:
            stream.seek(offset)
            require(stream.read(4) == magic, "Wrong boot files.")


def lock_marker(stream):
    # Cooperative single writer. Closing the handle releases the lock even on exit.
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)


def sync_directory(folder):
    if os.name == "nt":
        return  # Python cannot portably fsync a Windows directory.
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw, *, resume=False):
    # During recovery keep the transaction name even if a second write fails.
    flags = os.O_TRUNC if resume else os.O_CREAT | os.O_EXCL
    flags |= os.O_WRONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError()
        stream.flush()
        os.fsync(stream.fileno())


def qr(text):
    code = qrcode.QRCode(border=4, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(text)
    code.make(fit=True)
    return code.make_image().get_image().convert("RGB")


def labels(out, data):
    wifi = qr(f'WIFI:T:WPA;S:{data["ssid"]};P:{data["key"]};;')
    camera = qr(ADDRESS)
    sheet = Image.new("RGB", (1200, 650), "white")
    draw = ImageDraw.Draw(sheet)
    for x, title, image in [(300, "1. Wi-Fi (private)", wifi), (900, "2. Camera", camera)]:
        draw.text((x, 55), title, fill="black", font=ImageFont.load_default(size=32), anchor="mm")
        sheet.paste(image, (x - image.width // 2, 365 - image.height // 2))
    for name, image, fmt in [("wifi-qr.png", wifi, "PNG"), ("camera-qr.png", camera, "PNG"),
                             ("camera-label.pdf", sheet, "PDF")]:
        buf = io.BytesIO()
        image.save(buf, fmt, resolution=200, quality=100)
        target = out / name
        if os.path.lexists(target):
            regular(target)
        temp = out / (".label-" + secrets.token_hex(8))
        write_new(temp, buf.getvalue())
        os.replace(temp, target)
    sync_directory(out)


def private_copy(out):
    require(out.is_dir() and (os.name == "nt" or
            (out.stat().st_uid == os.getuid() and out.stat().st_mode & 0o077 == 0)),
            "Use an owner-only output directory.")
    return decode(read_small(out / "device.json"))


def publish_first(temp, active):
    if os.name == "nt":
        # On Windows rename fails when the destination exists.
        os.rename(temp, active)
    elif sys.platform.startswith("linux"):
        # Plain POSIX rename may overwrite a file created after our check.
        import ctypes
        rename = ctypes.CDLL(None, use_errno=True).renameat2
        if rename(-100, os.fsencode(temp), -100, os.fsencode(active), 1):
            raise OSError(ctypes.get_errno(), "No-replace rename failed")
    else:
        raise Refused("Provisioning requires Windows or Linux.")


def apply(command, boot, out):
    active = boot / CONFIG
    names = [p for p in boot.iterdir() if p.name.upper() == CONFIG]
    require(len(names) <= 1 and (not names or names[0] == active))
    pending = [p for p in boot.iterdir() if p.name.upper().startswith("KC-")]
    old = read_small(active) if names else None
    current = decode(old) if old else None
    if command == "resume":
        data = private_copy(out)
        raw = encode(data)
        if raw == old and not pending:
            sync_directory(boot)
            labels(out, data)
            return
        require(data["previous"] == (digest(old) if old else None))
        if current:
            require(data["device"] == current["device"] and
                    data["generation"] == current["generation"] + 1)
        # Only the matching private backup may recover an incomplete handoff.
        temp = boot / ("KC-" + digest(raw) + ".TMP")
        require(pending == [temp], "No matching pending operation.")
        regular(temp)
        labels(out, data)
        write_new(temp, raw, resume=True)
    else:
        require(not pending, "Pending operation. Use resume with the original private folder.")
        require((command == "rotate") == bool(current), "Wrong operation for existing setup.")
        data = fresh(old)
        raw = encode(data)
        temp = boot / ("KC-" + digest(raw) + ".TMP")
        out.mkdir(mode=0o700)
        write_new(out / "device.json", raw)
        labels(out, data)
        sync_directory(out.parent)
        write_new(temp, raw)
    require(read_small(temp) == raw)
    sync_directory(boot)
    if old:
        require(read_small(active) == old)
        os.replace(temp, active)
    else:
        require(not os.path.lexists(active), "Already provisioned.")
        publish_first(temp, active)
    sync_directory(boot)
    require(read_small(active) == raw)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. Use --help.\n")


def main(argv=None):
    parser = Parser(allow_abbrev=False)
    parser.add_argument("command", choices=["provision", "rotate", "resume", "label"])
    parser.add_argument("--boot", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--mock", action="store_true", help="temporary fixture directory only")
    parser.add_argument("--show-qr", action="store_true")
    args = parser.parse_args(argv)
    try:
        out = local_path(args.out)
        require(not any((p / ".git").is_file() or (p / ".git" / "HEAD").is_file()
                        for p in (out, *out.parents)),
                "Keep private output outside Git.")
        if args.command == "label":
            require(args.boot is None, "Label uses only the private folder.")
            labels(out, private_copy(out))
        else:
            require(args.boot is not None, "Boot directory required.")
            boot = local_path(args.boot)
            require(out != boot and boot not in out.parents and out not in boot.parents,
                    "Keep the private folder separate.")
            check_boot(boot, args.mock)
            with (boot / "KIDSCAM.VER").open("r+b") as marker:
                lock_marker(marker)
                apply(args.command, boot, out)
        if args.show_qr:
            import tkinter as tk
            window = tk.Tk()
            window.title("Private Wi-Fi QR")
            picture = tk.PhotoImage(file=str(out / "wifi-qr.png"))
            tk.Label(window, image=picture).pack()
            window.mainloop()
        print("Private files ready. Keep them offline and safely eject any boot volume.")
        return 0
    except Refused as error:
        print(str(error), file=sys.stderr)
    except (Exception, KeyboardInterrupt):
        print("Setup incomplete. Check the volume and private copy before retrying.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
