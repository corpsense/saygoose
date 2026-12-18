"""Install hash-pinned wheels into a fresh copy of the embedded Python runtime."""

import hashlib
import json
import os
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


def starter(mode):
    if mode is None or mode == "quality":
        return "turbo"
    if mode == "mixed":
        return "small"
    if mode == "fast":
        return "tiny"
    raise ValueError("Invalid dictation mode")


SHARED = {
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}
CHECKS = {
    "turbo": {
        "config.json": "b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e",
        "model.bin": "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",
        "preprocessor_config.json": "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711",
        "tokenizer.json": "297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd",
        "vocabulary.json": "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1",
    },
    "tiny": {
        **SHARED,
        "config.json": "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
        "model.bin": "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
    },
    "small": {
        **SHARED,
        "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
        "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    },
}


def localize(english, russian):
    return russian if os.environ.get("FLOW_SETUP_LANGUAGE") == "ru" else english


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
            status(localize("Downloading components", "Загружаем компоненты")
                   + f" · {len(files)}/{len(selected)}")
    pip = folder / packages["pip"][0].rsplit("/", 1)[1]
    files.remove(pip)
    qt = folder / packages["PySide6_Essentials"][0].rsplit("/", 1)[1]
    files.remove(qt)
    unpack_qt(qt, SITE)
    tools = folder / "tools"
    with ZipFile(pip) as wheel:
        wheel.extractall(tools)
    status(localize("Installing libraries…", "Устанавливаем библиотеки…"))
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

    model = starter(os.environ.get("FLOW_SETUP_MODE"))

    def valid():
        for name, digest in CHECKS[model].items():
            path = MODELS / model / name
            if not path.is_file():
                return False
            with path.open("rb") as src:
                if hashlib.file_digest(src, "sha256").hexdigest() != digest:
                    return False
        return True

    if not valid():
        label = localize("Downloading ", "Загружаем ") + models.label(model)
        status(label + "…")
        models.download(model, lambda p: status(f"{label} · {p}%"), threading.Event())
        if not valid():
            raise ValueError(models.label(model) + " SHA-256 mismatch")
    status(localize("Testing offline dictation…", "Проверяем запуск распознавания…"))
    import main  # Exercise the native GUI and Windows dependencies without opening a window.
    from speech import Speech

    Speech().warm(dict(DEFAULTS, model=model, device="cpu"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        install(Path(folder), "--gpu" in sys.argv)
    # A fresh interpreter processes the newly installed pywin32.pth at startup.
    subprocess.run([sys.executable, "-X", "utf8", "-c", "import bootstrap; bootstrap.prepare()"], check=True)
