"""Stable bootstrap for the signed, application-only Windows channel."""

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
SOURCE = "https://raw.githubusercontent.com/corpsense/whisper_local/main/app"
FORMAT = "flow-windows-x64-app-v1"
FILES = frozenset(
    """flow.ico studio.png Inter.ttf Inter-OFL.txt main.py engine_host.py ducking.py updates.py storage.py audio.py models.py
    native.py pipeline.py speech.py cloud.py russian.py editing.py overlay.py settings.py hub.py visual.py""".split()
)


def number(version):
    if not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", version):
        raise ValueError("Invalid version")
    return tuple(map(int, version.split(".")))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def describe(folder, version):
    files = {}
    for name in sorted(FILES):
        path = folder / name
        files[name] = {"size": path.stat().st_size, "sha256": digest(path)}
    return {"format": FORMAT, "version": version, "files": files}


def message(data):
    body = {key: value for key, value in data.items() if key != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("ascii")


def validate(data):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if set(data) != {"format", "version", "files", "signature"} or data["format"] != FORMAT:
        raise ValueError("Unknown format")
    number(data["version"])
    files = data["files"]
    if not isinstance(files, dict) or set(files) != FILES:
        raise ValueError("Invalid file list")
    for item in files.values():
        if type(item["size"]) is not int or not 0 < item["size"] <= 16 * 1024**2:
            raise ValueError("Invalid size")
        if not re.fullmatch("[a-f0-9]{64}", item["sha256"]):
            raise ValueError("Invalid digest")
    key = bytes.fromhex((BASE / "release.pub").read_text().strip())
    Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(data["signature"]), message(data))


def directory(data):
    return BASE / ("flow-" + hashlib.sha256(message(data)).hexdigest())


def matches(path, item):
    return (
        path.is_file()
        and not path.is_symlink()
        and path.stat().st_size == item["size"]
        and digest(path) == item["sha256"]
    )


def verify(folder, data):
    validate(data)
    if folder.resolve() != directory(data) or folder.is_junction():
        raise ValueError("Invalid application path")
    for name, item in data["files"].items():
        if not matches(folder / name, item):
            raise ValueError("Changed file: " + name)


def active():
    # The initial installation is the fallback if a revision becomes unreadable.
    try:
        data = json.loads((BASE / "flow.active").read_bytes())
        folder = directory(data)
        verify(folder, data)
        return folder
    except Exception:
        return None


def activate(folder, data):
    verify(folder, data)
    previous = active()
    with tempfile.NamedTemporaryFile(dir=BASE, delete=False) as marker:
        tmp = Path(marker.name)
        marker.write(json.dumps(data).encode("ascii"))
        marker.flush()
        os.fsync(marker.fileno())
    try:
        if previous and previous != folder:
            (BASE / "flow.previous").write_bytes((BASE / "flow.active").read_bytes())
        tmp.replace(BASE / "flow.active")
    finally:
        tmp.unlink(missing_ok=True)


def clean_previous(current):
    # Only remove files from the last signed application once its successor starts.
    marker = BASE / "flow.previous"
    if not marker.is_file() or current == BASE:
        return
    try:
        data = json.loads(marker.read_bytes())
        folder = directory(data)
        if folder == current or current != active():
            return
        verify(folder, data)
        for name in FILES:
            (folder / name).unlink()
        marker.unlink()
        folder.rmdir()  # Leaves unexpected files alone.
    except Exception:
        return


def boot():
    folder = active()
    if folder:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(folder))
        from main import main

        sys.exit(main())
