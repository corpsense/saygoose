"""Independent data durability and first-start checks on private fixtures only."""
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

src = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(src))
lab = tempfile.TemporaryDirectory()
for k in list(os.environ):
    if k.endswith("_HOME"):
        del os.environ[k]
for k in ("TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME"):
    os.environ[k] = lab.name
sys.modules["sounddevice"] = Mock()

import main, storage

assert storage.ROOT.parent == Path(lab.name)
assert Path(main.__file__).parent == src and Path(storage.__file__).parent == src


class DataSafety(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=lab.name))) / "profile"
        self.enterContext(patch.object(main, "ROOT", self.home))
        self.enterContext(patch.object(main.channel, "BASE", self.home.parent))
        self.enterContext(patch.object(main, "Store", new=lambda: self.make()))
        self.file = self.home / "flow.sqlite"

    def make(self):
        db = storage.Store(self.home)
        self.addCleanup(db.db.close)
        return db

    def test_existing_model_missing_not_switched(self):
        db = self.make()
        db.save({"model": "large-v3", "first_case": "lower", "ui": "en"})
        db.db.close()
        with patch.object(main.models, "ready", side_effect=lambda name: name == "tiny"):
            db = main.open_profile()
        self.assertEqual((db.cfg["model"], db.cfg["first_case"]), ("large-v3", "lower"))

    def test_first_start_detects_local_model_and_setup_language(self):
        (self.home.parent / "setup-ru").touch()
        with patch.object(main.models, "ready", side_effect=lambda name: name == "tiny"):
            db = main.open_profile()
        self.assertEqual((db.cfg["model"], db.cfg["ui"], db.cfg["first_case"]), ("tiny", "ru", "upper"))
        db.save({"ui": "en"})
        db.db.close()
        with patch.object(main.models, "ready", return_value=False):
            self.assertEqual(main.open_profile().cfg["ui"], "en")

    def test_preview_pruning_matches_actual_delete_without_mutation(self):
        db = self.make()
        # Establish all seven visible rows before reducing the retention period.
        db.save({"days": 0})
        now = time.time()
        with patch.object(storage.time, "time", return_value=now) as clock:
            for age in (365, 61, 31, 30, 29, 1, 0):
                clock.return_value = now - age * 86400
                db.add(str(age), str(age), 1.0, "test", 11)
            clock.return_value = now
            self.assertEqual(db.expiring_count(0), 0)
            self.assertEqual(db.expiring_count(365), 0)
            self.assertEqual(db.expiring_count(60), 2)
            self.assertEqual(db.expiring_count(30), 3)
            self.assertEqual(db.expiring_count(1), 5)
            self.assertEqual(len(db.records()), 7)
            self.assertEqual(db.db.execute("SELECT COUNT(*) FROM history").fetchone()[0], 7)
            db.save({"days": 30})
            self.assertEqual(len(db.records()), 4)
            self.assertEqual(db.db.execute("SELECT COUNT(*) FROM history").fetchone()[0], 4)
            self.assertEqual(db.expiring_count(30), 0)

    def test_pref_bytes_do_not_select_another_encoding(self):
        for index, value in enumerate(("3\0", "1\0\0\0", sqlite3.Binary(b"1"), "\ufeff2")):
            with self.subTest(case=index):
                folder = self.home / str(index)
                db = storage.Store(folder)
                db.save(dict(days=30, history=True, audio=True, local=False, engine="openai", edit="openai"))
                ref = db.add("keep", "keep", 1, "test", 11, b"record")
                with db.db:
                    db.db.execute("UPDATE history SET at=at-7*86400 WHERE id=?", (ref[0],))
                    db.db.execute("UPDATE prefs SET value=? WHERE key='days'", (value,))
                    db.db.execute("UPDATE prefs SET value=? WHERE key='local'", ("f\0a\0l\0s\0e\0",))
                db.db.close()
                db = storage.Store(folder)
                self.addCleanup(db.db.close)
                self.assertEqual(len(db.records()), 1)
                self.assertTrue(db.records()[0]["saved"])
                self.assertFalse(db.cfg["history"])
                self.assertTrue(db.cfg["local"])
                self.assertEqual((db.cfg["engine"], db.cfg["edit"]), ("local", "rules"))
                self.assertEqual(db.invalid_prefs, {"days", "local"})
                self.assertEqual(db.db.execute("SELECT value FROM prefs WHERE key='days'").fetchone()[0],
                                 bytes(value) if not isinstance(value, str) else value)

    def test_db_declared_encoding_and_valid_legacy_values(self):
        for encoding in ("UTF-8", "UTF-16le", "UTF-16be"):
            with self.subTest(encoding=encoding):
                folder = self.home / encoding
                folder.mkdir(parents=True)
                conn = sqlite3.connect(folder / "flow.sqlite")
                conn.execute(f"PRAGMA encoding='{encoding}'")
                conn.execute("CREATE TABLE prefs(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                conn.close()
                db = storage.Store(folder)
                db.save(dict(days=180, prompt="тест · text 🪿", local=True, first_case="lower"))
                db.db.close()
                db = storage.Store(folder)
                self.addCleanup(db.db.close)
                self.assertFalse(db.invalid_prefs)
                self.assertEqual(db.cfg["prompt"], "тест · text 🪿")
                self.assertEqual(db.cfg["days"], 180)
                self.assertEqual(db.cfg["first_case"], "lower")

    def test_corrupt_name_cannot_activate_default_pruning(self):
        db = self.make()
        db.save({"days": 0, "history": True})
        db.add("keep", "keep", 1, "test", 11)
        with db.db:
            db.db.execute("UPDATE history SET at=at-365*86400")
            db.db.execute("UPDATE prefs SET key=? WHERE key='days'", ("day\0",))
        db.db.close()
        db = self.make()
        self.assertIn("days", db.invalid_prefs)
        self.assertFalse(db.cfg["history"])
        self.assertFalse(db.cfg["updates"])
        self.assertTrue(db.cfg["local"])
        self.assertEqual(len(db.records()), 1)
        self.assertEqual(db.db.execute("SELECT count(*) FROM prefs WHERE key=?", ("day\0",)).fetchone()[0], 1)
        db.save(dict(days=0, history=True, local=True))
        db.db.close()
        db = self.make()
        self.assertTrue(db.cfg["history"])
        self.assertEqual(len(db.records()), 1)

    def test_bad_retention_rejects_partial_resume(self):
        db = self.make()
        db.save({"audio": True, "days": 90, "history": True})
        db.add("keep", "keep", 1, "test", 11, b"test")
        with db.db:
            db.db.execute("UPDATE prefs SET value='-1' WHERE key='days'")
        db.db.close()
        db = self.make()
        self.assertEqual(len(db.records()), 1)
        with self.assertRaises(ValueError):
            db.save({"history": True})
        db.add("no", "no", 1, "test", 11, b"test")
        self.assertEqual(len(db.records()), 1)
        db.save({"days": 30, "history": True})
        db.add("confirmed", "confirmed", 1, "test", 11, b"test")
        self.assertEqual(len(db.records()), 2)
        self.assertFalse(db.records()[0]["saved"])

    def test_busy_db_cannot_block_delivery_for_seconds(self):
        db = self.make()
        other = sqlite3.connect(self.file)
        try:
            other.execute("BEGIN IMMEDIATE")
            start = time.perf_counter()
            with self.assertRaises(sqlite3.OperationalError):
                db.add("no", "no", 1, "test", 11)
            elapsed = time.perf_counter() - start
        finally:
            other.rollback()
            other.close()
        print("Writer blocked (ms)", round(elapsed * 1000, 1))
        self.assertLess(elapsed, 0.8)
        self.assertEqual(db.records(), [])

    def test_exception_wont_replace_user_data(self):
        self.home.mkdir()
        original = b"NOT A DATABASE" * 50
        self.file.write_bytes(original)
        with self.assertRaises(sqlite3.DatabaseError):
            main.open_profile()
        self.assertEqual(self.file.read_bytes(), original)


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        lab.cleanup()
