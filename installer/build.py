"""Build the Windows x64 network installer using Python 3.12 and .NET Framework."""

import argparse
import json
import os
import re
import shutil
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


def sign(path, thumbprint, timestamp):
    if not thumbprint:
        return
    tool = shutil.which("signtool.exe")
    if not tool:
        raise RuntimeError("Add Windows SDK signtool.exe to PATH for signing")
    subprocess.run([tool, "sign", "/sha1", thumbprint, "/fd", "SHA256",
                    "/tr", timestamp, "/td", "SHA256", str(path)], check=True)
    subprocess.run([tool, "verify", "/pa", "/tw", "/v", str(path)], check=True)


def build(thumbprint=None, timestamp=None):
    if (thumbprint or timestamp) and not (
        re.fullmatch(r"[a-fA-F0-9]{40}", thumbprint or "")
        and re.fullmatch(r"https?://[^\s]+", timestamp or "")
    ):
        raise ValueError("Provide both a certificate thumbprint and an RFC 3161 timestamp URL")
    version = json.loads((APP / "release.json").read_bytes())["version"]
    if not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", version):
        raise ValueError("Invalid version")
    output = PROJECT / "download" / "SayGooseSetup.exe"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        launcher = Path(work) / "Flow.exe"
        metadata = Path(work) / "Version.cs"
        metadata.write_text(
            'using System.Reflection;\n'
            f'[assembly: AssemblyVersion("{version}.0")]\n'
            '[assembly: AssemblyProduct("SayGoose")]\n'
            '[assembly: AssemblyTitle("SayGoose — Offline Voice Typing for Windows")]\n'
            '[assembly: AssemblyCompany("corpsense")]\n', encoding="utf-8")
        compile_exe("Launcher", launcher, metadata)
        sign(launcher, thumbprint, timestamp)
        payload = Path(work) / "payload.zip"
        with ZipFile(payload, "w", ZIP_DEFLATED) as archive:
            archive.write(launcher, launcher.name)
            for name in FILES:
                archive.write(APP / name, name)
            archive.write(APP / "release.json", "flow.original")
            for name in ("bootstrap.py", "wheels.json", "runtime_layout.py"):
                archive.write(INSTALLER / name, name)
        candidate = Path(work) / "FlowSetup.exe"
        compile_exe("Setup", candidate, metadata, "/resource:" + str(payload) + ",payload")
        sign(candidate, thumbprint, timestamp)
        shutil.copyfile(candidate, output)
    # The compatibility name must carry the same PE, timestamps and signature.
    legacy = output.with_name("FlowSetup.exe")
    shutil.copyfile(output, legacy)
    if output.read_bytes() != legacy.read_bytes():
        raise RuntimeError("Installer alias differs")
    print(output, legacy)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sign-thumbprint", help="Windows CurrentUser/My code signing certificate")
    parser.add_argument("--timestamp-url", help="Issuer's RFC 3161 service")
    args = parser.parse_args()
    build(args.sign_thumbprint, args.timestamp_url)
