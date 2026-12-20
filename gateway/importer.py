"""Single-writer Linux simulation. Only fixtures in a temporary directory."""
import os
from pathlib import Path
import stat
import tempfile

from tools import setup_camera as pc


def replace(path, raw):
    temp = path.with_suffix(".tmp")
    if os.path.lexists(temp):
        pc.regular(temp)
        temp.unlink()
    pc.write_new(temp, raw)
    os.replace(temp, path)
    pc.sync_directory(path.parent)


def trusted_read(path):
    info = path.lstat()
    pc.require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o600)
    return pc.read_small(path)


def install(root, revoke, on_applied=None):
    root = pc.local_path(root)
    pc.require(Path(tempfile.gettempdir()).resolve() in root.parents)
    boot = pc.local_path(root / "boot")
    pc.check_boot(boot, mock=True)
    pc.require(not any(p.name.upper().startswith("KC-") or
                       (p.name.upper() == pc.CONFIG and p.name != pc.CONFIG)
                       for p in boot.iterdir()))
    store = pc.local_path(root / "trusted")
    store.mkdir(mode=0o700, exist_ok=True)
    pc.sync_directory(root)
    info = store.stat()
    pc.require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700)
    active = store / "device.json"
    receipt = store / "handoff.pending"
    source = boot / pc.CONFIG
    old = trusted_read(active) if os.path.lexists(active) else None
    if old is not None:
        pc.decode(old)
    pending = trusted_read(receipt) if os.path.lexists(receipt) else None
    incoming = pc.read_small(source) if os.path.lexists(source) else None
    raw = incoming if incoming is not None else old
    pc.require(raw is not None)
    fingerprint = pc.digest(raw).encode("ascii")
    pc.require(pending is None or pending == fingerprint)
    # Only a durable local receipt permits finishing cleanup of an equal generation.
    if incoming is not None and not (pending and old == incoming):
        pc.validate_transition(old, incoming)
        if pending is None:
            replace(receipt, fingerprint)
        replace(active, incoming)
    pc.sync_directory(store)
    pc.require(trusted_read(active) == raw)
    generation = pc.decode(raw)["generation"]
    revoke(generation)
    if incoming is not None:
        pc.require(pc.read_small(source) == raw)
        source.unlink()
    if incoming is not None or pending:
        pc.sync_directory(boot)
        receipt.unlink()
        pc.sync_directory(store)
    if on_applied is not None:
        on_applied(raw, generation)
    return generation
