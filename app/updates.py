"""Signed differential GitHub updates and legacy offline installers."""

import errno
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar
from urllib.parse import urlsplit

import channel
from channel import number
from storage import ROOT

VERSION = "3.0.5"
APP = Path(__file__).resolve().parent
PUBLIC = channel.BASE / "release.pub"
INSTALLED = channel.BASE == (Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FlowVoice").resolve()


def failure_kind(exc):
    """Return a fixed diagnostic code. Never forward a path, URL or traceback to the UI."""
    if isinstance(exc, OSError):
        code = getattr(exc, "winerror", None)
        if exc.errno == errno.ENOSPC or code in (39, 112):
            return "space"
        if (exc.errno == errno.ENAMETOOLONG or code == 206
                or (code == 3 and len(str(exc.filename or "")) >= 248)):
            return "path"
        if isinstance(exc, PermissionError) or code in (5, 32, 33):
            return "access"
    return "check"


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


class UnexpectedFile(ValueError):
    """Received bytes disagree with the signed size or digest."""


T = TypeVar("T")


def retry_download(source: str, stop: threading.Event, fetch: Callable[[bool], T]) -> T:
    if stop.is_set():
        raise InterruptedError
    if not source.lower().startswith("https://"):
        return fetch(False)

    import httpx2 as http

    try:
        return fetch(False)
    except http.HTTPStatusError as exc:
        if (
            exc.response.status_code not in (408, 500, 502, 503, 504)
            or "retry-after" in exc.response.headers
        ):
            raise
    except UnexpectedFile:
        if source.rstrip("/") != channel.SOURCE:
            raise
    except (http.NetworkError, http.TimeoutException, http.RemoteProtocolError):
        pass
    if stop.wait(0.75):
        raise InterruptedError
    return fetch(True)


def latest(source, stop=None):
    cancel = stop if stop is not None else threading.Event()
    raw = retry_download(source, cancel, lambda _: read_manifest(source, cancel))
    data = json.loads(raw)
    if source.rstrip("/") == channel.SOURCE and "format" not in data:
        raise ValueError("Unexpected channel format")
    return data if validate(data) else None


def read_manifest(source: str, stop: threading.Event) -> bytearray:
    raw = bytearray()
    with blocks(source, "release.json") as chunks:
        for chunk in chunks:
            if stop.is_set():
                raise InterruptedError
            if len(raw) + len(chunk) > 32768:
                raise ValueError("Size")
            raw.extend(chunk)
    return raw


def download_size(data):
    if "format" not in data:
        return data["size"]
    return sum(
        item["size"]
        for name, item in data["files"].items()
        if not channel.matches(APP / name, item)
    )


def fetch_module(source: str, name: str, item: dict, partial: Path, stop: threading.Event) -> None:
    def download(retry: bool) -> None:
        path = name
        if retry and source.rstrip("/") == channel.SOURCE:
            # A CDN may still cache the previous revision under the branch URL.
            path += "?sha256=" + item["sha256"]
        with partial.open("wb") as out, blocks(source, path) as chunks:
            for chunk in chunks:
                if stop.is_set():
                    raise InterruptedError
                if out.tell() + len(chunk) > item["size"]:
                    raise UnexpectedFile("Oversize")
                out.write(chunk)
        if not channel.matches(partial, item):
            raise UnexpectedFile("Corrupt download")

    retry_download(source, stop, download)


def stage_files(source, data, stop):
    if not INSTALLED:
        raise ValueError("Update requires installed SayGoose")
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
                if not channel.matches(partial, item):
                    raise ValueError("Corrupt copy")
            else:
                fetch_module(source, name, item, partial, stop)
            if stop.is_set():
                raise InterruptedError
            if name.endswith(".py"):
                compile(partial.read_bytes(), name, "exec")
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
    channel.verify(folder, data)
    if stop.is_set():
        raise InterruptedError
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


# Early web installers predate flow.original. These are hashes of the complete
# canonical file lists verified against their signed public releases.
_LEGACY_BASES = {
    "2.0.4": "b3f813564b715faf8ecd142ea723d0f82447705b609aad03ab47140a8fa47f2b",
    "2.1.0": "91dbc961568b0f4e1bbdff066bde804c9725d0b2929ac3da819edcbc09802bc9",
    "2.2.0": "278cf325fd9c3ad182cb00e0c2a66bf522c3fc3625a2b5399c8453234fb276f5",
}


def _previous():
    base = channel.BASE
    if not INSTALLED or APP == base or channel.active() != APP:
        return None
    marker = base / "flow.previous"
    if marker.is_file():
        data = json.loads(marker.read_bytes())
        path = channel.directory(data)
        channel.verify(path, data)
    else:
        path = base
        original = base / "flow.original"
        if original.is_file():
            data = json.loads(original.read_bytes())
            channel.validate(data)
        else:
            data = channel.describe(base, "0.0.0")
            for version, expected in _LEGACY_BASES.items():
                data["version"] = version
                if hashlib.sha256(channel.message(data)).hexdigest() == expected:
                    break
            else:
                return None
        if not all(channel.matches(base / key, item) for key, item in data["files"].items()):
            return None
    if number(data["version"]) >= number(VERSION):
        return None
    return path, data


def rollback_version() -> str | None:
    try:
        candidate = _previous()
        return candidate[1]["version"] if candidate else None
    except Exception:
        return None


def rollback(version: str):
    """Explicit local operation only. Normal update validation still rejects downgrades."""
    candidate = _previous()
    if not candidate or candidate[1]["version"] != version:
        raise ValueError("The previous release is unavailable")
    folder, data = candidate
    if folder == channel.BASE:
        (folder / "flow.active").unlink()
    else:
        channel.activate(folder, data)


def restart():
    if INSTALLED:
        subprocess.Popen([str(channel.BASE / "Flow.exe")], cwd=channel.BASE)


def launch(path, data, automatic):
    if not validate(data):
        raise ValueError("Invalid release")
    if "format" in data:
        if not INSTALLED:
            raise ValueError("Update requires installed SayGoose")
        channel.verify(path, data)
        # Keep at most one previous signed revision. Don't delete a staged
        # upgrade that is being reinstalled after an explicit rollback.
        marker = channel.BASE / "flow.previous"
        if marker.is_file():
            try:
                older = json.loads(marker.read_bytes())
                if channel.directory(older) != path:
                    channel.clean_previous(APP)
            except (OSError, ValueError, TypeError):
                pass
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
