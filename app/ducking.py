"""Scoped volume reduction. The child restores on stop or parent pipe EOF."""

import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path


def outputs():
    from pycaw.constants import DEVICE_STATE, EDataFlow
    from pycaw.utils import AudioUtilities

    for device in AudioUtilities.GetAllDevices(
        data_flow=EDataFlow.eRender.value, device_state=DEVICE_STATE.ACTIVE.value
    ):
        try:
            yield device.id, device.EndpointVolume
        except Exception:
            continue


class Levels:
    def __init__(self):
        self.saved = {}
        self.deadline = 0.0

    def apply(self, endpoints, reduction):
        self.expire()
        self.deadline = 0.0
        factor = 1 - max(10, min(90, reduction)) / 100
        for key, volume in endpoints:
            if key in self.saved:
                # The same endpoint may return with a new COM object.
                _, original, lowered = self.saved[key]
                self.saved[key] = (volume, original, lowered)
                continue
            try:
                original = volume.GetMasterVolumeLevelScalar()
                if volume.GetMute() or original <= 0:
                    continue
                lowered = original * factor
                volume.SetMasterVolumeLevelScalar(lowered, None)
                self.saved[key] = (volume, original, lowered)
                actual = volume.GetMasterVolumeLevelScalar()
                if abs(actual - lowered) <= 0.015:
                    self.saved[key] = (volume, original, actual)
            except Exception:
                continue

    def expire(self):
        if self.deadline and time.monotonic() >= self.deadline:
            self.saved.clear()
            self.deadline = 0.0

    def retry(self, endpoints):
        self.expire()
        for key, volume in endpoints:
            if key not in self.saved:
                continue
            _, original, lowered = self.saved[key]
            try:
                if abs(volume.GetMasterVolumeLevelScalar() - lowered) < 0.0005:
                    volume.SetMasterVolumeLevelScalar(original, None)
            except Exception:
                continue
            # A manual adjustment also settles this endpoint permanently.
            del self.saved[key]

    def restore(self):
        self.retry([(key, entry[0]) for key, entry in self.saved.items()])
        if self.saved and not self.deadline:
            self.deadline = time.monotonic() + 15


def serve():
    commands = queue.Queue()

    def read():
        try:
            while data := os.read(sys.stdin.fileno(), 1):
                commands.put(data[0])
        finally:
            commands.put(None)

    threading.Thread(target=read, daemon=True).start()
    levels = Levels()
    active = 0
    try:
        # COM objects stay on this thread. Discard taps already released on startup.
        while True:
            try:
                command = commands.get(timeout=1 if active or levels.saved else None)
                if command is None:
                    break
                if not command:
                    levels.restore()
                active = command
            except queue.Empty:
                pass
            levels.expire()
            if (active or levels.saved) and commands.empty():
                try:
                    devices = list(outputs())
                    if commands.empty():
                        if active:
                            levels.apply(devices, active)
                        else:
                            levels.retry(devices)
                except Exception:
                    pass
    finally:
        levels.restore()
        # The endpoint can survive the COM object we saved (e.g. USB resume).
        # EOF skips the normal retry loop. Reopen only for a pending restore.
        for delay in (0, 0.15):
            if not levels.saved:
                break
            if delay:
                time.sleep(delay)
            try:
                levels.retry(list(outputs()))
            except Exception:
                pass  # The device may genuinely have gone away.


class SoundGuard:
    def __init__(self):
        self.process = None

    def start(self, cfg):
        if not cfg["duck"]:
            return
        try:
            if not self.process or self.process.poll() is not None:
                self.process = subprocess.Popen(
                    [sys.executable, "-u", str(Path(__file__).resolve())],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            self.process.stdin.write(bytes([cfg["reduction"]]))
            self.process.stdin.flush()
        except (OSError, ValueError):
            self.close()

    def stop(self):
        if self.process:
            try:
                self.process.stdin.write(bytes([0]))
                self.process.stdin.flush()
            except (OSError, ValueError):
                self.close()

    def close(self):
        p, self.process = self.process, None
        if p:
            try:
                p.stdin.close()
            except OSError:
                pass
            try:
                threading.Thread(target=p.wait, daemon=True).start()
            except (RuntimeError, OSError):
                pass  # EOF was already sent. No waiter is needed to restore volume.


if __name__ == "__main__":
    serve()
