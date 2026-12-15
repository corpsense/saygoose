"""Signed differential GitHub updates and legacy offline installers."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import channel
from channel import number
from storage import ROOT

VERSION = "2.2.0"
APP = Path(__file__).resolve().parent
PUBLIC = channel.BASE / "release.pub"
INSTALLED = channel.BASE == (Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FlowVoice").resolve()


def message(data):
    return f"Flow/windows-x64\n{data['version']}\n{data['size']}\n{data['sha256']}\n".encode(
        "ascii"
    )


def validate(data):
    if "format" in data:
        channel.validate(data)
        return number(data["version"]) > number(VERSION)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if type(data["size"]) is not int or not 0 < data["size"] <= 4294967295:
        raise ValueError("Size")
    if not re.fullmatch("[a-f0-9]{64}", data["sha256"]):
        raise ValueError("SHA-256")
    key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(PUBLIC.read_text().strip()))
    key.verify(bytes.fromhex(data["signature"]), message(data))
    return number(data["version"]) > number(VERSION)


def source_ok(source):
    if source.lower().startswith("https://"):
        url = urlsplit(source)
        return bool(
            url.hostname and not (url.username or url.password or url.query or url.fragment)
        )
    return Path(source).is_absolute() and not source.startswith(("\\\\", "//"))


@contextmanager
def blocks(source, filename):
    if not source_ok(source):
        raise ValueError("Source")
    if source.lower().startswith("https://"):
        import httpx2 as http

        with http.stream(
            "GET",
            source.rstrip("/") + "/" + filename,
            timeout=25,
            follow_redirects=False,
            headers={"Accept-Encoding": "identity"},
        ) as response:
            response.raise_for_status()
            yield response.iter_raw(chunk_size=256 * 1024)
    else:
        with (Path(source) / filename).open("rb") as f:
            yield iter(lambda: f.read(1024**2), b"")


def latest(source):
    raw = bytearray()
    with blocks(source, "release.json") as chunks:
        for chunk in chunks:
            if len(raw) + len(chunk) > 32768:
                raise ValueError("Size")
            raw.extend(chunk)
    data = json.loads(raw)
    if source.rstrip("/") == channel.SOURCE and "format" not in data:
        raise ValueError("Unexpected channel format")
    return data if validate(data) else None


def download_size(data):
    if "format" not in data:
        return data["size"]
    return sum(
        item["size"]
        for name, item in data["files"].items()
        if not channel.matches(APP / name, item)
    )


def stage_files(source, data, stop):
    if not INSTALLED:
        raise ValueError("Update requires installed Flow")
    folder = channel.directory(data)
    if folder == APP or folder.resolve() != folder:
        raise ValueError("Invalid staging directory")
    folder.mkdir(exist_ok=True)
    if folder.is_junction() or folder.is_symlink():
        raise ValueError("Invalid staging directory")
    for name, item in data["files"].items():
        if stop.is_set():
            raise InterruptedError
        target = folder / name
        if channel.matches(target, item):
            continue
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            partial = Path(tmp.name)
        try:
            existing = APP / name
            if channel.matches(existing, item):
                partial.write_bytes(existing.read_bytes())
            else:
                with partial.open("wb") as out, blocks(source, name) as chunks:
                    for chunk in chunks:
                        if stop.is_set():
                            raise InterruptedError
                        if out.tell() + len(chunk) > item["size"]:
                            raise ValueError("Oversize")
                        out.write(chunk)
            if not channel.matches(partial, item):
                raise ValueError("Corrupt download")
            if name.endswith(".py"):
                compile(partial.read_bytes(), name, "exec")
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
    channel.verify(folder, data)
    return folder


def stage(source, data, stop):
    if not validate(data):
        raise ValueError("Old version")
    if "format" in data:
        return stage_files(source, data, stop)
    base = ROOT / "updates"
    base.mkdir(parents=True, exist_ok=True)
    target = base / ("Flow-" + data["version"] + ".exe")
    digest = hashlib.sha256()
    size = 0
    with tempfile.NamedTemporaryFile(dir=base, delete=False, suffix=".part") as tmp:
        partial = Path(tmp.name)
    try:
        with partial.open("wb") as out, blocks(source, "Setup.exe") as chunks:
            for chunk in chunks:
                if stop.is_set():
                    raise InterruptedError
                size += len(chunk)
                if size > data["size"]:
                    raise ValueError("Oversize")
                digest.update(chunk)
                out.write(chunk)
        if size != data["size"] or digest.hexdigest() != data["sha256"]:
            raise ValueError("Corrupt download")
        partial.replace(target)
        return target
    finally:
        partial.unlink(missing_ok=True)


def launch(path, data, automatic):
    if not validate(data):
        raise ValueError("Invalid release")
    if "format" in data:
        if not INSTALLED:
            raise ValueError("Update requires installed Flow")
        channel.activate(path, data)
        return
    # Keep the verified file open without write or delete sharing until CreateProcess.
    import win32con
    import win32file

    handle = win32file.CreateFile(
        str(path),
        win32con.GENERIC_READ,
        win32con.FILE_SHARE_READ,
        None,
        win32con.OPEN_EXISTING,
        0,
        None,
    )
    try:
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != data["sha256"]:
                raise ValueError("Changed file")
        args = [str(path)]
        if automatic and INSTALLED:
            args.extend(["--apply", str(os.getpid())])
        subprocess.Popen(args, cwd=path.parent)
    finally:
        handle.Close()
