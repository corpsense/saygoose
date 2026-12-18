"""Exercise interrupted HTTP transfers against an isolated loopback server."""
import hashlib
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer"))
import bootstrap


class DefaultSetup(unittest.TestCase):
    def test_multilingual_model_and_language(self):
        self.assertEqual(bootstrap.starter("mixed"), "small")
        self.assertEqual(bootstrap.starter("fast"), "tiny")
        self.assertEqual(bootstrap.starter(None), "turbo")
        self.assertEqual(bootstrap.starter("quality"), "turbo")
        self.assertEqual(set(bootstrap.CHECKS["turbo"]), {
            "config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json",
        })
        self.assertTrue(all(len(bytes.fromhex(value)) == 32 for value in bootstrap.CHECKS["turbo"].values()))
        with self.assertRaises(ValueError):
            bootstrap.starter("unknown")
        for model in ("tiny", "small"):
            checks = bootstrap.CHECKS[model]
            self.assertEqual(set(checks), {"model.bin", "config.json", "tokenizer.json", "vocabulary.txt"})
            self.assertTrue(all(len(bytes.fromhex(value)) == 32 for value in checks.values()))
        with patch.dict(bootstrap.os.environ, {"FLOW_SETUP_LANGUAGE": "en"}):
            self.assertEqual(bootstrap.localize("Install", "Установить"), "Install")
        with patch.dict(bootstrap.os.environ, {"FLOW_SETUP_LANGUAGE": "ru"}):
            self.assertEqual(bootstrap.localize("Install", "Установить"), "Установить")


class WheelRecovery(unittest.TestCase):
    def setUp(self):
        self.payload = b"a" * (16 * 1024**2) + b"last range"
        starts = self.starts = []
        data = self.payload

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                lo, hi = map(int, self.headers["Range"][6:].split("-"))
                starts.append(lo)
                hi = min(hi, len(data) - 1)
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {lo}-{hi}/{len(data)}")
                self.send_header("Content-Length", str(hi + 1 - lo))
                self.end_headers()
                # Break the second HTTP transfer after four bytes.
                self.wfile.write(data[lo:lo+4] if len(starts) == 2 else data[lo:hi+1])

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/sample.whl"
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_disconnect_retries_only_last_range(self):
        with patch.object(bootstrap.time, "sleep"):
            file = bootstrap.fetch(self.folder, (self.url, hashlib.sha256(self.payload).hexdigest()))
        self.assertEqual(self.starts, [0, 16777216, 16777216])
        self.assertEqual(file.read_bytes(), self.payload)

    def test_wrong_digest_aborts_install(self):
        with patch.object(bootstrap.time, "sleep"), self.assertRaises(ValueError):
            bootstrap.fetch(self.folder, (self.url, "0" * 64))


class StageLayout(unittest.TestCase):
    def test_selective_qt_unpack(self):
        from zipfile import ZipFile
        from runtime_layout import unpack_qt

        keep = {
            "PySide6/Qt6Core.dll", "PySide6/QtWidgets.pyd", "PySide6/QtSvg.pyd",
            "PySide6/plugins/platforms/qwindows.dll", "PySide6/plugins/platforms/qoffscreen.dll",
            "PySide6/plugins/styles/qmodernwindowsstyle.dll", "PySide6/Qt6Network.dll",
            "PySide6/support/signature/loader.py", "PySide6/translations/qtbase_ru.qm",
            "pyside6_essentials-6.12.1.dist-info/licenses/LICENSE.txt",
        }
        omit = {"PySide6/Qt6Quick.dll", "PySide6/QtQuick.pyd", "PySide6/qml/QtQuick/test.png",
                "PySide6/qmlls.exe", "PySide6/Qt6Designer.dll", "PySide6/designer.exe",
                "PySide6/include/tool.h", "PySide6/plugins/qmltooling/test.dll"}
        with tempfile.TemporaryDirectory() as tmp:
            wheel = Path(tmp) / "qt.whl"
            output = Path(tmp) / "site"
            with ZipFile(wheel, "w") as data:
                for name in keep | omit:
                    data.writestr(name, b"fixture")
            unpack_qt(wheel, output)
            files = {f.relative_to(output).as_posix() for f in output.rglob("*") if f.is_file()}
            self.assertEqual(files, keep)

    def test_unknown_wheel_layout_fails_before_extraction(self):
        from zipfile import ZipFile
        from runtime_layout import unpack_qt

        for bad in ("foreign/file", "PySide6/../file", "PySide6//part", "PySide6/data:stream"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                wheel = Path(tmp) / "qt.whl"
                with ZipFile(wheel, "w") as data:
                    data.writestr("PySide6/Qt6Core.dll", b"fixture")
                    data.writestr(bad, b"fixture")
                with self.assertRaises(ValueError):
                    unpack_qt(wheel, Path(tmp) / "site")
                self.assertFalse((Path(tmp) / "site").exists())


if __name__ == "__main__":
    unittest.main()
