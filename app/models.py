"""Download immutable files with bounded retries and LFS checksum validation."""

import errno
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import cache
from pathlib import Path

import psutil

from storage import MODELS

GIGA = "gigaam-v4"
GIGA_WEIGHTS = "v4_ctc.int8.onnx"
GIGA_FILES = {GIGA_WEIGHTS, "LICENSE.txt", "v4_ctc_e2e_vocab.txt", "config.json"}
REPOS = {
    GIGA: "istupakov/gigaam-v4-onnx",
    "tiny": "Systran/faster-whisper-tiny",
    "small": "Systran/faster-whisper-small",
    "turbo": "dropbox-dash/faster-whisper-large-v3-turbo",
    "large-v3": "Systran/faster-whisper-large-v3",
}
FILES = {
    "model.bin",
    "config.json",
    "preprocessor_config.json",
    "tokenizer.json",
    "vocabulary.txt",
    "vocabulary.json",
}


def label(name):
    return "GigaAM v4 · CTC" if name == GIGA else "Whisper " + name.capitalize()


_INCOMPLETE = ".saygoose-replacing"


def ready(name):
    if name not in REPOS:
        return False
    folder = MODELS / name
    files = GIGA_FILES if name == GIGA else ("config.json", "model.bin", "tokenizer.json")
    try:
        if (folder / _INCOMPLETE).exists():
            return False
        for file in files:
            info = (folder / file).stat()
            if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
                return False
            if file == GIGA_WEIGHTS and info.st_size != 247197219:
                return False
    except OSError:
        return False
    return True


@cache
def cuda_installed() -> bool:
    """Check our runtime, not the system driver. Setup changes require a restart."""
    folder = Path(sys.executable).parent / "Lib/site-packages/nvidia"
    return all((folder / name).is_file() for name in (
        "cublas/bin/cublas64_12.dll",
        "cublas/bin/cublasLt64_12.dll",
        "cudnn/bin/cudnn64_9.dll",
        "cuda_runtime/bin/cudart64_12.dll",
    ))


def cpu_fallback(name: str, device: str) -> str | None:
    """Lack of CUDA changes the device, never an installed model."""
    if (device in ("auto", "cuda") and name in ("turbo", "large-v3")
            and not cuda_installed() and not ready(name)):
        return next((candidate for candidate in ("small", "tiny") if ready(candidate)), None)
    return None


PRESETS = {"quality": "turbo", "mixed": "small", "fast": "tiny"}


def preset(name: str) -> dict:
    return dict(model=PRESETS[name], language="auto", mixed=True, review=False,
                device="auto", engine="local", power="balanced", profile="balanced")


def apply_setup(store, folder: Path, new_profile: bool) -> bool:
    """Apply an installer selection once, without overriding later settings changes."""
    marker = folder / "setup-mode"
    try:
        mode, setup_id, scope = marker.read_text(encoding="ascii").strip().split(":")
    except (OSError, ValueError):
        return False
    if mode not in PRESETS or not setup_id or scope not in ("new", "apply"):
        return False
    if not new_profile and scope != "apply":
        return False
    if store.cfg.get("setup_id") == setup_id or not ready(PRESETS[mode]):
        return False
    store.save(dict(preset(mode), setup_id=setup_id))
    return True


def available_memory() -> tuple[int, int]:
    """Free RAM and usable first-device CUDA memory in MiB. Never probe on the Qt thread."""
    ram = psutil.virtual_memory().available // 2**20
    if not cuda_installed():
        return ram, 0
    try:
        result = subprocess.run(
            [
                str(Path(os.environ["SystemRoot"]) / "System32/nvidia-smi.exe"),
                "--id=0",
                "--query-gpu=memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            timeout=3,
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return ram, max(0, int(result.stdout.strip()))
    except (OSError, ValueError, subprocess.SubprocessError):
        return ram, 0


def cpu_threads():
    """Limit each local recognizer to the available processor budget."""
    try:
        allowed = len(psutil.Process().cpu_affinity())
    except (AttributeError, OSError, psutil.Error):
        allowed = os.cpu_count() or 1
    try:
        cores = psutil.cpu_count(logical=False)
    except (OSError, psutil.Error):
        cores = None
    return max(1, min(5, allowed, cores or allowed))


def recommend(ram: int, gpu: int, language: str) -> dict | None:
    """Conservative headroom estimates, not model requirements or performance guarantees."""
    installed = {name for name in REPOS if ready(name)}
    for name, vram in (("turbo", 3584), ("large-v3", 6144), ("small", 2048), ("tiny", 1024)):
        if name in installed and ram >= 2048 and gpu >= vram:
            if name == "tiny" and language == "ru" and GIGA in installed:
                break
            return dict(model=name, device="auto", profile="balanced", power="balanced")
    order = [("small", 2048), ("tiny", 768), ("turbo", 4096), ("large-v3", 6144)]
    if cpu_threads() <= 2:
        order[0], order[1] = order[1], order[0]
    if language != "en":
        order.insert(0 if language == "ru" else len(order), (GIGA, 1024))
    for name, memory in order:
        if name in installed and ram >= memory:
            return dict(
                model=name,
                device="cpu",
                profile="fast",
                power="eco" if name == GIGA and ram < 2048 else "balanced",
            )
    return None


def fetch(client, url, headers=None, cancelled=None):
    import httpx2 as http

    cancelled = cancelled or threading.Event()
    for attempt in range(12):
        if cancelled.is_set():
            raise InterruptedError("Загрузка отменена")
        try:
            with client.stream("GET", url, headers=headers or {}) as response:
                response.raise_for_status()
                if headers:
                    expected = "bytes " + headers["Range"].split("=")[1] + "/"
                    if response.status_code != 206 or not response.headers.get(
                        "content-range", ""
                    ).startswith(expected):
                        raise ValueError("Range unavailable")
                content = bytearray()
                for block in response.iter_bytes(chunk_size=65536):
                    if cancelled.is_set():
                        raise InterruptedError("Загрузка отменена")
                    if len(content) + len(block) > 64 * 1024**2:
                        raise OSError("Слишком большой ответ")
                    content.extend(block)
                return bytes(content)
        except http.HTTPStatusError as e:
            if e.response.status_code < 500 or attempt == 11:
                raise
        except http.HTTPError:
            if attempt == 11:
                raise
        cancelled.wait(min(3, 0.5 + attempt * 0.25))


_download_locks = {name: threading.Lock() for name in REPOS}


class ModelSpaceError(OSError):
    """The staged model and missing download parts cannot fit on this volume."""


def _check_path(path):
    if path.is_symlink() or path.is_junction():
        raise PermissionError("Linked model path")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise PermissionError("Redirected model path")


def _managed_folder(name, files):
    if name not in REPOS:
        raise ValueError("Unknown model")
    dest = MODELS / name
    # Never unlink through a redirected profile or model directory. Check
    # the complete set before removing or replacing even the first file.
    for folder in (MODELS.parent, MODELS, dest):
        _check_path(folder)
    for file in files:
        _check_path(dest / file)
    return dest


def remove(name):
    """Remove only known model files. A cancelled download can still be closing."""
    lock = _download_locks[name]
    if not lock.acquire(blocking=False):
        raise BlockingIOError("Model busy")
    try:
        files = GIGA_FILES if name == GIGA else FILES
        dest = _managed_folder(name, files)
        for file in files:
            _managed_folder(name, (file,))
            (dest / file).unlink(missing_ok=True)
    finally:
        lock.release()


def download(name, progress, cancelled, *, expected=None):
    """Check all staged files, including optional installer pins, before publishing."""
    if cancelled.is_set():
        return
    with _download_locks[name]:
        if cancelled.is_set():
            return
        import httpx2 as http

        with http.Client(
            follow_redirects=True,
            timeout=22,
            limits=http.Limits(max_keepalive_connections=10, keepalive_expiry=40),
        ) as client:
            try:
                _download(client, name, progress, cancelled, expected)
            except InterruptedError:
                if not cancelled.is_set():
                    raise


_CHUNK = 4 * 1024**2


def _check_space(dest, revision, entries, weights):
    # The final file and range parts coexist until the digest has been computed.
    # A resumed transfer needs space only for missing parts and the staged set.
    total = sum(entry["size"] for entry in entries.values())
    size = entries[weights]["size"]
    for start in range(0, size, _CHUNK):
        part = dest / f"{revision}-{start}.chunk"
        _check_path(part)
        length = min(_CHUNK, size - start)
        if not part.is_file() or part.stat().st_size != length:
            total += length
    try:
        free = shutil.disk_usage(dest).free
    except OSError:
        return  # Some filesystems cannot report available space.
    if free < total:
        raise ModelSpaceError(errno.ENOSPC, "Not enough disk space for model")


def _check_transfer(dest, stage, *paths):
    # Re-check after blocking network or filesystem operations, including
    # before cleanup. Never descend into a redirected parent or staging area.
    _managed_folder(dest.name, ())
    _check_path(stage)
    for path in paths:
        _check_path(path)


def _drop_parts(dest, stage, revision, size):
    for start in range(0, size, _CHUNK):
        part = dest / f"{revision}-{start}.chunk"
        try:
            _check_transfer(dest, stage, part)
            part.unlink(missing_ok=True)
        except OSError:
            return  # Do not roll back a committed model due to cache cleanup.


def _weights(client, url, revision, tmp, size, progress, cancelled):
    chunk = _CHUNK
    offsets = range(0, size, chunk)
    dest = tmp.parent.parent

    def part(start):
        if cancelled.is_set():
            return
        stop = min(start + chunk, size)
        target = dest / f"{revision}-{start}.chunk"
        _check_transfer(dest, tmp.parent, target)
        if target.is_file() and target.stat().st_size == stop - start:
            return
        data = fetch(client, url, {"Range": f"bytes={start}-{stop - 1}"}, cancelled)
        if len(data) != stop - start:
            raise OSError("Неполный ответ")
        pending = tmp.parent / target.name
        _check_transfer(dest, tmp.parent, pending, target)
        with pending.open("xb") as part_file:
            part_file.write(data)
        _check_transfer(dest, tmp.parent, pending, target)
        pending.replace(target)

    with ThreadPoolExecutor(5) as pool:
        tasks = [pool.submit(part, start) for start in offsets]
        try:
            for i, task in enumerate(as_completed(tasks)):
                task.result()
                if cancelled.is_set():
                    raise InterruptedError("Загрузка отменена")
                progress(round(100 * (i + 1) / len(offsets)))
        finally:
            # Do not keep downloading queued parts after the first failed range.
            for task in tasks:
                task.cancel()
    digest = hashlib.sha256()
    _check_transfer(dest, tmp.parent, tmp)
    with tmp.open("xb") as out:
        for i in offsets:
            if cancelled.is_set():
                raise InterruptedError("Загрузка отменена")
            cached = dest / f"{revision}-{i}.chunk"
            _check_transfer(dest, tmp.parent, cached)
            data = cached.read_bytes()
            digest.update(data)
            out.write(data)
    return digest.hexdigest()


def _publish(dest, stage, files, weights, cancelled):
    # A crash or failed rollback must not make a mixed model appear usable.
    # A successful retry clears the marker, leaving previous backups alone.
    marker = dest / _INCOMPLETE
    _check_transfer(dest, stage, marker)
    recovering = marker.exists()
    marker.mkdir(exist_ok=True)
    undo = []
    try:
        for file in files:
            if cancelled.is_set():
                raise InterruptedError("Загрузка отменена")
            target = dest / file
            _check_transfer(dest, stage, target, stage / file)
            if file != weights:
                old = stage / (".old-" + file) if target.is_file() else None
                if old:
                    _check_path(old)
                    target.replace(old)
                undo.append((target, old))
            (stage / file).replace(target)
    except BaseException:
        restored = True
        for target, old in reversed(undo):
            try:
                _check_transfer(dest, stage, target)
                if old:
                    _check_path(old)
                    old.replace(target)
                else:
                    target.unlink(missing_ok=True)
            except OSError:
                restored = False
        if restored and not recovering:
            _check_transfer(dest, stage, marker)
            marker.rmdir()
        raise
    _check_transfer(dest, stage, marker)
    marker.rmdir()


def _download(client, name, progress, cancelled, expected=None):
    repo = REPOS[name]
    revisions = {
        GIGA: "fd46e027c4be9f94f56d2aa53443aacf7dad340d",
        "tiny": "d90ca5fe260221311c53c58e660288d3deb8d356",
        "small": "536b0662742c02347bc0e980a01041f333bce120",
        "turbo": "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
    }
    revision = "/revision/" + revisions[name] if name in revisions else ""
    meta = json.loads(
        fetch(
            client,
            "https://huggingface.co/api/models/" + repo + revision + "?blobs=true",
            cancelled=cancelled,
        )
    )
    sha = meta["sha"]
    if not re.fullmatch("[0-9a-f]{40}", sha) or revisions.get(name, sha) != sha:
        raise OSError("Неожиданная версия модели")
    allowed = GIGA_FILES if name == GIGA else FILES
    weights = GIGA_WEIGHTS if name == GIGA else "model.bin"
    required = GIGA_FILES if name == GIGA else {"config.json", "model.bin", "tokenizer.json"}
    entries = {}
    for entry in meta["siblings"]:
        file = entry["rfilename"]
        if file not in allowed:
            continue
        size = entry["size"]
        limit = 6 * 1024**3 if file == weights else 64 * 1024**2
        if file in entries or type(size) is not int or not 0 < size <= limit:
            raise OSError("Некорректное описание модели")
        entries[file] = entry
    if not required <= entries.keys() or (
        expected is not None and entries.keys() != expected.keys()
    ):
        raise OSError("Неполная модель")
    files = sorted(entries, key=lambda f: f == weights)
    dest = _managed_folder(name, files)
    dest.mkdir(exist_ok=True, parents=True)
    _check_space(dest, sha, entries, weights)
    _managed_folder(name, files)
    stage = Path(tempfile.mkdtemp(dir=dest, prefix=".incoming-"))
    discard = committed = False
    try:
        for file in files:
            if cancelled.is_set():
                return
            entry = entries[file]
            size = entry["size"]
            lfs = entry.get("lfs") or {}
            url = f"https://huggingface.co/{repo}/resolve/{sha}/{file}"
            tmp = stage / file
            if file == weights:
                digest = _weights(client, url, sha, tmp, size, progress, cancelled)
                discard = True  # A bad digest must invalidate the cached ranges.
                if name == GIGA and (
                    size != 247197219
                    or digest != "0baf443323183ebd8570fdf22c2221820dd37a2d4f2e22cd44ba53c35ea7479a"
                ):
                    raise OSError("Контрольная сумма модели не совпала")
            else:
                data = fetch(client, url, cancelled=cancelled)
                _check_transfer(dest, stage, tmp)
                with tmp.open("xb") as target:
                    target.write(data)
                digest = hashlib.sha256(data).hexdigest()
                if not lfs and entry.get("blobId"):
                    blob = hashlib.sha1(f"blob {size}\0".encode() + data, usedforsecurity=False)
                    if blob.hexdigest() != entry["blobId"]:
                        raise OSError("Контрольная сумма модели не совпала")
            if tmp.stat().st_size != size:
                raise OSError("Неполная загрузка")
            if (file == weights or lfs) and digest != lfs.get("sha256"):
                raise OSError("Контрольная сумма модели не совпала")
            if expected is not None and digest != expected[file]:
                raise OSError("Контрольная сумма модели не совпала")
        # Verified parts are reusable when the final file is locked.
        discard = False
        _managed_folder(name, files)
        _publish(dest, stage, files, weights, cancelled)
        committed = discard = True
    finally:
        if discard:
            _drop_parts(dest, stage, sha, entries[weights]["size"])
        try:
            _check_transfer(dest, stage)
            if committed or not any(stage.glob(".old-*")):
                shutil.rmtree(stage, ignore_errors=True)
        except OSError:
            pass  # Leave a recoverable stage or a redirected directory alone.
