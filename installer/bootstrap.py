"""Install hash-pinned wheels into a fresh copy of the embedded Python runtime."""

import hashlib
import json
from http.client import IncompleteRead
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

from runtime_layout import unpack_qt

ROOT = Path(__file__).resolve().parent
SITE = Path(sys.executable).parent / "Lib/site-packages"


def status(text):
    print(text, flush=True)


def fetch(folder, entry):
    url, digest = entry
    file = folder / url.rsplit("/", 1)[1]
    # Only complete ranges are appended. A failed transfer retries the same offset.
    block = 16 * 1024**2
    offset = 0
    total = None
    attempts = 0
    while total is None or offset < total:
        try:
            request = Request(url, headers={"Range": f"bytes={offset}-{offset + block - 1}"})
            with urlopen(request, timeout=40) as response:
                if response.status == 200:
                    # An intermediary may ignore Range. Replace, never append, a full reply.
                    with file.open("wb") as target:
                        shutil.copyfileobj(response, target, 1024 * 1024)
                    break
                header = response.headers.get("Content-Range", "")
                size = int(header.rsplit("/", 1)[-1])
                end = min(offset + block, size)
                if (response.status != 206 or header != f"bytes {offset}-{end - 1}/{size}"
                        or end <= offset or (total is not None and size != total)):
                    raise ValueError("Invalid wheel range")
                data = response.read(block + 1)
                if len(data) != end - offset:
                    raise IncompleteRead(data)
            with file.open("r+b" if offset else "wb") as target:
                target.seek(offset)
                target.write(data)
                target.truncate()
            offset, total, attempts = end, size, 0
            if size > 4 * block:
                status(f"{file.name.split('-')[0]} · {offset * 100 // total}%")
        except (OSError, ValueError, IncompleteRead):
            attempts += 1
            if attempts >= 6:
                raise
            time.sleep(min(4, attempts))
    with file.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch: {file.name}")
    return file


def install(folder, gpu):
    packages = json.loads((ROOT / "wheels.json").read_text())
    selected = [v for k, v in packages.items() if gpu or not k.startswith("nvidia-")]
    files = []
    with ThreadPoolExecutor(4) as pool:
        tasks = [pool.submit(fetch, folder, entry) for entry in selected]
        for task in as_completed(tasks):
            files.append(task.result())
            status(f"Загружаем компоненты · {len(files)} из {len(selected)}")
    pip = folder / packages["pip"][0].rsplit("/", 1)[1]
    files.remove(pip)
    qt = folder / packages["PySide6_Essentials"][0].rsplit("/", 1)[1]
    files.remove(qt)
    unpack_qt(qt, SITE)
    tools = folder / "tools"
    with ZipFile(pip) as wheel:
        wheel.extractall(tools)
    status("Устанавливаем библиотеки…")
    subprocess.run(
        [sys.executable, "-B", "-c",
         "import sys, runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pip',run_name='__main__')",
         str(tools), "--isolated", "install", "--no-index",
         "--no-deps", "--no-cache-dir", "--no-compile", "--no-warn-script-location", *files],
        check=True, stdout=subprocess.DEVNULL,
    )


def prepare():
    import models
    from storage import MODELS, DEFAULTS

    checks = {
        "config.json": "eb16dc8c33a2c2260152d9b539c8e8aeb61fcbc46b21ea1a7eaee2cac6d63790",
        "LICENSE.txt": "d02ed0afc408cb4ed5eb34b233096ad8c3db8b6751cd9385276a6725dbf92925",
        "v4_ctc.int8.onnx": "0baf443323183ebd8570fdf22c2221820dd37a2d4f2e22cd44ba53c35ea7479a",
        "v4_ctc_e2e_vocab.txt": "c6a37fab667d53c37e66835c90083808daa116c3993c5e93ce518b5a3896de6e",
    }

    def valid():
        for name, digest in checks.items():
            path = MODELS / models.GIGA / name
            if not path.is_file():
                return False
            with path.open("rb") as src:
                if hashlib.file_digest(src, "sha256").hexdigest() != digest:
                    return False
        return True

    if not valid():
        status("Загружаем GigaAM v4…")
        models.download(models.GIGA, lambda p: status(f"Загружаем GigaAM v4 · {p}%"), threading.Event())
        if not valid():
            raise ValueError("GigaAM SHA-256 mismatch")
    status("Проверяем запуск распознавания…")
    import main  # Exercise the native GUI and Windows dependencies without opening a window.
    from speech import Speech

    Speech().warm(dict(DEFAULTS, model=models.GIGA, device="cpu"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        install(Path(folder), "--gpu" in sys.argv)
    # A fresh interpreter processes the newly installed pywin32.pth at startup.
    subprocess.run([sys.executable, "-X", "utf8", "-c", "import bootstrap; bootstrap.prepare()"], check=True)
