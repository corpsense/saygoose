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


if __name__ == "__main__":
    unittest.main()
