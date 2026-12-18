"""Download immutable files with bounded retries and LFS checksum validation."""

import hashlib
from functools import cache
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx2 as http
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


def ready(name):
    folder = MODELS / name
    if name == GIGA:
        return (
            all((folder / f).is_file() for f in GIGA_FILES)
            and (folder / GIGA_WEIGHTS).stat().st_size == 247197219
        )
    return all((folder / f).is_file() for f in ("config.json", "model.bin", "tokenizer.json"))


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


def recommend(ram: int, gpu: int, language: str) -> dict | None:
    """Conservative headroom estimates, not model requirements or performance guarantees."""
    installed = {name for name in REPOS if ready(name)}
    for name, vram in (("turbo", 3584), ("large-v3", 6144), ("small", 2048), ("tiny", 1024)):
        if name in installed and ram >= 2048 and gpu >= vram:
            if name == "tiny" and language == "ru" and GIGA in installed:
                break
            return dict(model=name, device="auto", profile="balanced", power="balanced")
    order = [("small", 2048), ("tiny", 768), ("turbo", 4096), ("large-v3", 6144)]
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


def download(name, progress, cancelled):
    # A previous dialog can still be closing its HTTP streams.
    with (
        _download_locks[name],
        http.Client(
            follow_redirects=True,
            timeout=22,
            limits=http.Limits(max_keepalive_connections=10, keepalive_expiry=40),
        ) as client,
    ):
        try:
            _download(client, name, progress, cancelled)
        except InterruptedError:
            if not cancelled.is_set():
                raise


def _download(client, name, progress, cancelled):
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
    files = GIGA_FILES if name == GIGA else FILES
    weights = GIGA_WEIGHTS if name == GIGA else "model.bin"
    dest = MODELS / name
    dest.mkdir(exist_ok=True, parents=True)
    for entry in sorted(meta["siblings"], key=lambda e: e["rfilename"] == weights):
        file = entry["rfilename"]
        if file not in files:
            continue
        if cancelled.is_set():
            return
        size = entry["size"]
        url = f"https://huggingface.co/{repo}/resolve/{meta['sha']}/{file}"
        tmp = dest / (file + ".tmp")
        if file != weights:
            tmp.write_bytes(fetch(client, url, cancelled=cancelled))
        else:
            chunk = 4 * 1024**2

            def part(start):
                if cancelled.is_set():
                    return
                stop = min(start + chunk, size)
                target = dest / f"{meta['sha']}-{start}.chunk"
                if target.is_file() and target.stat().st_size == stop - start:
                    return
                data = fetch(client, url, {"Range": f"bytes={start}-{stop - 1}"}, cancelled)
                if len(data) != stop - start:
                    raise IOError("Неполный ответ")
                target.write_bytes(data)

            offsets = range(0, size, chunk)
            with ThreadPoolExecutor(5) as pool:
                tasks = [pool.submit(part, start) for start in offsets]
                for i, task in enumerate(as_completed(tasks)):
                    task.result()
                    if cancelled.is_set():
                        return
                    progress(round(100 * (i + 1) / len(offsets)))
            digest_state = hashlib.sha256()
            with tmp.open("wb") as out:
                for i in offsets:
                    if cancelled.is_set():
                        break
                    data = (dest / f"{meta['sha']}-{i}.chunk").read_bytes()
                    digest_state.update(data)
                    out.write(data)
            if cancelled.is_set():
                tmp.unlink(missing_ok=True)
                return
            digest = digest_state.hexdigest()
            ok = digest == entry["lfs"]["sha256"]
            if name == GIGA:
                ok = (
                    ok
                    and digest == "0baf443323183ebd8570fdf22c2221820dd37a2d4f2e22cd44ba53c35ea7479a"
                )
            for i in offsets:
                (dest / f"{meta['sha']}-{i}.chunk").unlink()
            if not ok:
                tmp.unlink()
                raise IOError("Контрольная сумма модели не совпала")
        if tmp.stat().st_size != size:
            raise IOError("Неполная загрузка")
        if cancelled.is_set():
            return
        tmp.replace(dest / file)
    if not ready(name):
        raise IOError("Неполная модель")
