"""Build the Windows x64 network installer using Python 3.12 and .NET Framework."""

import os
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

INSTALLER = Path(__file__).resolve().parent
PROJECT = INSTALLER.parent
APP = PROJECT / "app"
FILES = """flow.ico
studio.png
Inter.ttf
Inter-OFL.txt
main.py
engine_host.py
ducking.py
updates.py
channel.py
release.pub
storage.py
audio.py
models.py
native.py
pipeline.py
speech.py
cloud.py
russian.py
editing.py
overlay.py
settings.py
hub.py
visual.py""".split()
COMPILER = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"


def compile_exe(name, output, *extra):
    subprocess.run([
        COMPILER, "/nologo", "/target:winexe", "/platform:x64", "/codepage:65001",
        "/win32icon:" + str(APP / "flow.ico"), "/out:" + str(output),
        "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
        *extra, INSTALLER / (name + ".cs"), INSTALLER / "Maintenance.cs"
    ], check=True)


def build():
    output = PROJECT / "download" / "FlowSetup.exe"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        launcher = Path(work) / "Flow.exe"
        compile_exe("Launcher", launcher)
        payload = Path(work) / "payload.zip"
        with ZipFile(payload, "w", ZIP_DEFLATED) as archive:
            archive.write(launcher, launcher.name)
            for name in FILES:
                archive.write(APP / name, name)
            archive.write(APP / "release.json", "flow.original")
            for name in ("bootstrap.py", "wheels.json", "runtime_layout.py"):
                archive.write(INSTALLER / name, name)
        compile_exe("Setup", output, "/resource:" + str(payload) + ",payload")
    print(output)


if __name__ == "__main__":
    build()
