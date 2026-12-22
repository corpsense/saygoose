"""SQLite integrity checks. Only isolated, synthetic stores. No application or devices."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest

src = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(src))
import storage

assert Path(storage.__file__).parent == src


class RecordIntegrity(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="record-integrity-")))
        self.db = self.open(self.home)
        self.db.save({"days": 0, "history": True})

    def open(self, path):
        store = storage.Store(path)
        self.addCleanup(store.db.close)
        return store

    def add(self, text="valid sample", raw="Sample"):
        return self.db.add(raw, text, 2, "Whisper Tiny", 235)

    def test_snippet_whitespace_survives_save_edit_and_reopen(self):
        code = "    return result\n\n"
        self.db.put("snippet", [dict(phrase="  return ", value=code)])
        old = self.db.terms("snippet")[0]
        self.assertEqual(old["phrase"], "return")
        self.assertEqual(old["value"], code)
        self.db.put("snippet", [dict(old, scope="editor")], previous=old)
        self.assertEqual(self.open(self.home).terms("snippet")[0]["value"], code)
        with self.assertRaises(ValueError):
            self.db.put("snippet", [dict(phrase="empty", value="\t \n")])

    def test_expired_record_cannot_be_used_before_hourly_cleanup(self):
        ref = self.add("expires")
        self.db.cfg["days"] = 1
        from unittest.mock import patch
        with patch.object(storage.time, "time", return_value=ref[1] + 86400):
            self.assertEqual(len(self.db.records("expires")), 1)
            self.assertEqual(self.db.stats()[0], 1)
            self.assertTrue(self.db.has_record(*ref))
        with patch.object(storage.time, "time", return_value=ref[1] + 86401):
            self.assertFalse(self.db.has_record(*ref))
            self.assertEqual(self.db.records("expires"), [])
            self.assertEqual(self.db.records(), [])
            self.assertEqual(self.db.stats()[0], 0)
            self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM history").fetchone()[0], 1)
            self.assertFalse(self.db.update_text(*ref, "too late"))
            self.assertEqual(self.db.prune(), 1)

    def test_stale_edit_and_delete_leave_the_new_revision_alone(self):
        ref = self.add("first")
        before = self.db.records()[0]
        self.assertTrue(self.db.update_text(*ref, "second"))
        self.assertFalse(self.db.has_record(*ref, expected=before))
        self.assertFalse(self.db.update_text(*ref, "stale", expected=before))
        self.assertFalse(self.db.delete_record(*ref, expected=before))
        now = self.db.records()[0]
        self.assertEqual(now["text"], "second")
        self.assertTrue(self.db.has_record(*ref, expected=now))
        self.assertTrue(self.db.delete_record(*ref, expected=now))

    def test_equal_ids_times_and_text_cannot_mix_transcripts(self):
        ref = self.add("same", "one")
        before = self.db.records()[0]
        with self.db.db:
            self.db.db.execute("UPDATE history SET raw='two'")
        self.assertFalse(self.db.has_record(*ref, expected=before))

    def test_stale_vocabulary_dialog_after_id_reuse(self):
        for kind in ("dict", "snippet"):
            self.db.put(kind, [dict(phrase="alpha", value="first", scope="code")])
            old = self.db.terms(kind)[0]
            self.db.delete("terms", old["id"])
            self.db.put(kind, [dict(phrase="alpha", value="second", scope="code")])
            replacement = self.db.terms(kind)[0]
            self.assertEqual(replacement["id"], old["id"])
            with self.assertRaises(ValueError):
                self.db.put(kind, [dict(old, value="stale")], previous=old)
            self.assertFalse(self.db.delete_term(kind, old))
            self.assertEqual(self.db.terms(kind), [replacement])
            self.db.put(kind, [dict(replacement, value="third")], previous=replacement)
            self.assertTrue(self.db.delete_term(kind, self.db.terms(kind)[0]))

    def test_remove_same_id_different_kind_rejected(self):
        self.db.put("dict", [dict(phrase="one", value="first")])
        old = self.db.terms("dict")[0]
        self.assertFalse(self.db.delete_term("snippet", old))
        self.assertEqual(self.db.terms("dict"), [old])

    def pref(self, key, value):
        with self.db.db:
            self.db.db.execute("INSERT OR REPLACE INTO prefs VALUES(?, ?)", (key, json.dumps(value)))

    def snapshot(self):
        # hex() lets the test inspect otherwise undecodable values without converting them.
        con = self.db.db
        return [tuple(row) for row in con.execute(
            "SELECT id,hex(at),hex(raw),hex(text),hex(duration),hex(words),"
            "hex(engine),hex(elapsed),hex(audio) FROM history ORDER BY id"
        )]

    def test_bad_text_isolated_in_first_page_and_search(self):
        self.add()
        with self.db.db:
            for column in ("raw", "text", "engine"):
                for bad in (None, b"wrong type", b"\xff", "bad\0field"):
                    key, _ = self.add("broken")
                    self.db.db.execute(f"UPDATE history SET {column}=? WHERE id=?", (bad, key))
        before = self.snapshot()
        self.assertEqual(["valid sample"], [r["text"] for r in self.db.records(limit=1)])
        self.assertEqual([], self.db.records("broken"))
        self.assertEqual(before, self.snapshot())

    def test_damaged_utf8_skipped_with_unicode_neighbours(self):
        self.add("Пример 🎙", "Слово Straße")
        for column in ("text", "raw", "engine"):
            key, _ = self.add("hidden")
            with self.db.db:
                self.db.db.execute(f"UPDATE history SET {column}=CAST(x'ff' AS TEXT) WHERE id=?", (key,))
        self.add("Контроль", "КОНТРОЛЬ")
        before = self.snapshot()
        self.assertEqual(["Контроль", "Пример 🎙"], [r["text"] for r in self.db.records()])
        self.assertEqual(["Пример 🎙"], [r["text"] for r in self.db.records("STRASSE")])
        self.assertEqual(["Пример 🎙"], [r["text"] for r in self.db.records("ПРИМЕР")])
        self.assertEqual(before, self.snapshot())
        self.assertEqual("ok", self.db.db.execute("PRAGMA integrity_check").fetchone()[0])

    def test_invalid_times_and_counters(self):
        ref = self.add()
        for column, values in {
            "at": [None, "bad", b"42", -1, 1e20, float("inf")],
            "elapsed": [None, "bad", -1, 1e70],
            "duration": [None, -1, 5e-324, b"42", float("inf")],
            "words": [None, -1, .2, "bad", float("inf"), 2**63 - 1, 2**63 - 1],
        }.items():
            for value in values:
                key, _ = self.add("broken")
                with self.db.db:
                    self.db.db.execute(f"UPDATE history SET {column}=? WHERE id=?", (value, key))
        before = self.snapshot()
        self.assertEqual([(r["id"], r["at"]) for r in self.db.records()], [ref])
        self.assertEqual(self.db.stats(), (2, 60, 0))
        self.assertEqual(self.db.stats(7), (2, 60, 0))
        self.assertEqual(before, self.snapshot())

    def test_counter_overflow_and_zero_duration(self):
        for value in (float("inf"), 2**63 - 1, 2**63 - 1):
            key, _ = self.add("broken")
            with self.db.db:
                self.db.db.execute("UPDATE history SET words=? WHERE id=?", (value, key))
        self.db.add("X", "Hello", 0, "legacy", 0)
        self.assertEqual(self.db.stats(), (1, 0, 0))
        self.assertEqual(4, len(self.snapshot()))

    def test_clean_paging_around_damaged_rows(self):
        for i in range(10):
            key, _ = self.add(f"Entry {i}")
            if i % 2:
                with self.db.db:
                    self.db.db.execute("UPDATE history SET text=NULL WHERE id=?", (key,))
        with self.db.db:
            self.db.db.execute("UPDATE history SET at=?", (time.time(),))
        for query in ("", "entry", "SAMPLE"):
            for offset, expected in ((0, [8, 6]), (2, [4, 2]), (4, [0]), (5, [])):
                page = self.db.records(query, limit=2, offset=offset)
                self.assertEqual([r["text"] for r in page], [f"Entry {i}" for i in expected])
            self.assertEqual([], self.db.records(query, limit=0))

    def test_damaged_dates_cannot_trigger_expiry(self):
        self.add()
        for at in (-1, float("-inf"), "not a date", None, time.time() - 86400 * 45):
            key, _ = self.add("old")
            with self.db.db:
                self.db.db.execute("UPDATE history SET at=? WHERE id=?", (at, key))
        self.assertEqual(self.db.expiring_count(30), 1)
        self.db.save({"days": 30})
        self.assertEqual(len(self.snapshot()), 5)
        self.assertEqual(len(self.db.records()), 1)
        self.assertEqual(self.db.prune(), 0)

    def test_stats_reflect_updates_and_external_commits(self):
        self.assertEqual(self.db.stats(), (0, 0, 0))
        ref = self.add()
        self.assertEqual(self.db.stats(), (2, 60, 0))
        self.assertEqual(self.db.stats(), (2, 60, 0))
        self.assertTrue(self.db.update_text(*ref, "Снова"))
        self.assertEqual(self.db.stats(), (1, 30, 0))
        other = self.open(self.home)
        self.assertEqual(other.stats(), (1, 30, 0))
        other.delete_record(*ref)
        self.assertEqual(self.db.stats(), (0, 0, 0))

    def test_append_stats_observe_the_same_filter_and_validate_each_change(self):
        from unittest.mock import patch
        self.add()
        self.assertEqual(self.db.stats(7), (2, 60, 0))
        with patch.object(storage.time, "time", return_value=time.time() - 10 * 86400):
            self.add("Out of range")
        self.assertEqual(self.db.stats(7), (2, 60, 0))
        self.db.add("X", "Bad time", float("inf"), "test", 0)
        self.assertEqual(self.db.stats(7), (2, 60, 0))
        self.add()
        self.add()
        self.assertEqual(self.db.stats(7), (6, 60, 0))
        self.assertEqual(self.db.stats(), (9, 68, 0))
        self.add()
        self.assertEqual(self.db.stats(), (11, 66, 0))
        self.db.delete("history")
        self.add()
        self.assertEqual(self.db.stats(), (2, 60, 0))

    def test_search_respects_literals_and_invalid_queries(self):
        self.add("A 25%_ increase 🪿", "Straße")
        self.add("25abc")
        self.assertEqual(len(self.db.records("%_")), 1)
        self.assertEqual(len(self.db.records("🪿")), 1)
        self.assertEqual(len(self.db.records("STRASSE")), 1)
        self.assertEqual(self.db.records("\ud800"), [])

    def test_uncommitted_stats_never_escape_rollback(self):
        self.add()
        self.assertEqual(self.db.stats(), (2, 60, 0))
        self.db.db.execute("DELETE FROM history")
        self.assertEqual(self.db.stats(), (0, 0, 0))
        self.db.db.rollback()
        self.assertEqual(self.db.stats(), (2, 60, 0))

    def test_scope_and_nontext_values_fail_closed(self):
        for kind in ("dict", "snippet"):
            self.db.put(kind, [{"phrase": "safe", "value": "Safe", "scope": "Code.exe, "}])
            with self.db.db:
                for column in ("phrase", "value", "scope"):
                    for index, value in enumerate((None, b"raw", "\0", " ")):
                        fields = dict(phrase=f"x{column}{index}", value="private", scope="code")
                        fields[column] = value
                        self.db.db.execute("INSERT INTO terms VALUES(NULL,?,?,?,?)",
                                           (kind, fields["phrase"], fields["value"], fields["scope"]))
            count = self.db.db.execute("SELECT count(*) FROM terms").fetchone()[0]
            self.assertEqual(["Safe"], [x["value"] for x in self.db.terms(kind)])
            self.assertEqual(self.db.db.execute("SELECT count(*) FROM terms").fetchone()[0], count)

    def test_invalid_utf8_term_and_null_scope(self):
        self.db.put("dict", [{"phrase": "Альфа", "value": "Alpha"}])
        with self.db.db:
            self.db.db.execute("INSERT INTO terms VALUES(NULL,'dict','private','secret',NULL)")
            self.db.db.execute("INSERT INTO terms VALUES(NULL,'dict',CAST(x'ff' AS TEXT),'B','')")
            self.db.db.execute("INSERT INTO terms VALUES(NULL,'dict','broken',CAST(x'ff' AS TEXT),'')")
            self.db.db.execute("INSERT INTO terms VALUES(NULL,'dict','scoped','secret',CAST(x'ff' AS TEXT))")
        self.assertEqual(["Alpha"], [i["value"] for i in self.db.terms("dict")])
        self.assertEqual(5, self.db.db.execute("SELECT COUNT(*) FROM terms").fetchone()[0])

    def test_recover_independent_app_preferences(self):
        for key, good, broken in (("styles", "chat", "unknown"),
                                  ("formats", ["verbatim"], [False]), ("rules", "Keep ⚙", 42)):
            mixed = {"chrome": good, "other": broken, "corrupt\0app": good}
            self.pref(key, json.dumps(mixed) if key == "rules" else mixed)
        raw_before = list(self.db.db.execute("SELECT key,hex(value) FROM prefs ORDER BY key"))
        other = self.open(self.home)
        self.assertEqual(other.invalid_prefs, frozenset({"styles", "formats", "rules"}))
        self.assertEqual(other.cfg["styles"], {"chrome": "chat"})
        self.assertEqual(other.cfg["formats"], {"chrome": ["verbatim"]})
        self.assertEqual(json.loads(other.cfg["rules"]), {"chrome": "Keep ⚙"})
        self.assertEqual(raw_before, list(other.db.execute("SELECT key,hex(value) FROM prefs ORDER BY key")))
        other.save({"theme": "dark"})
        self.assertEqual(raw_before, list(other.db.execute(
            "SELECT key,hex(value) FROM prefs WHERE key!='theme' ORDER BY key")))

    def test_broken_profile_containers_do_not_enable_rules(self):
        self.pref("rules", {"chrome": "should stay inactive"})
        self.pref("styles", ["chrome", "chat"])
        self.pref("formats", "verbatim")
        other = self.open(self.home)
        for key in ("styles", "formats", "rules"):
            self.assertIn(key, other.invalid_prefs)
            self.assertEqual(other.cfg[key], storage.DEFAULTS[key])

    def test_partial_read_does_not_weaken_validation_on_write(self):
        for key, value in (("styles", {"chrome": "chat", "other": "unknown"}),
                            ("formats", {"chrome": ["verbatim"], "other": [False]}),
                            ("rules", json.dumps({"chrome": "valid", "other": 12}))):
            with self.assertRaises(ValueError):
                self.db.save({key: value})
            self.assertEqual(self.db.cfg[key], storage.DEFAULTS[key])

    def test_unreadable_mic_not_replaced_with_default(self):
        for ui in ("ru", "en"):
            self.pref("ui", ui)
            for value in ("USB\0mic", False, "\ud800", None):
                self.pref("mic", value)
                other = self.open(self.home)
                self.assertIn("mic", other.invalid_prefs)
                self.assertEqual(other.cfg["mic"], "Выберите микрофон" if ui == "ru" else "Select a microphone")
                self.assertNotIn("·", other.cfg["mic"])
        self.pref("mic", "Older USB")
        self.assertEqual(self.open(self.home).cfg["mic"], "Older USB")
        self.pref("mic", "")
        self.assertEqual(self.open(self.home).cfg["mic"], "")

    def test_unreadable_key_does_not_implicitly_select_system_mic(self):
        self.pref("mic", "USB · WASAPI")
        with self.db.db:
            self.db.db.execute("UPDATE prefs SET key=CAST(x'ff' AS TEXT) WHERE key='mic'")
        other = self.open(self.home)
        self.assertIn("mic", other.invalid_prefs)
        self.assertTrue(other.cfg["mic"])
        other.save({"mic": ""})
        self.assertEqual(self.open(self.home).cfg["mic"], "")

    def test_history_repair_preserves_actual_audio_consent(self):
        for affected, changes in (("days", {"days": 0, "history": True}),
                                  ("days", {"days": 14, "history": True}),
                                  ("days", {"days": 14}),
                                  ("history", {"history": True})):
            with self.subTest(affected=affected, changes=changes):
                self.db.save({"history": True, "audio": True, "days": 30})
                self.pref(affected, "damaged")
                other = self.open(self.home)
                self.assertFalse(other.cfg["history"] or other.cfg["audio"])
                other.save({"theme": "dark"})
                self.assertIn(affected, self.open(self.home).invalid_prefs)
                other.save(changes)
                reopened = self.open(self.home)
                for key in ("history", "days", "audio"):
                    self.assertEqual(other.cfg[key], reopened.cfg[key], key)
                self.assertFalse(reopened.cfg["audio"])
                ref = reopened.add("A", "B", 1, "local", 1, b"example")
                if changes.get("history"):
                    self.assertIsNotNone(ref)
                    self.assertFalse(reopened.records()[0]["saved"])
                else:
                    self.assertIsNone(ref)

    def test_source_repair_never_silently_reactivates_updates(self):
        for changes in ({"update_source": "test-channel"}, {"update_source": "test-channel", "updates": True},
                        {"update_source": "test-channel", "updates": True, "auto_apply": True}):
            with self.subTest(changes=changes):
                self.db.save({"updates": True, "auto_apply": True})
                self.pref("update_source", None)
                other = self.open(self.home)
                self.assertFalse(other.cfg["updates"] or other.cfg["auto_apply"])
                other.save({"theme": "dark"})
                self.assertIn("update_source", self.open(self.home).invalid_prefs)
                other.save(changes)
                reopened = self.open(self.home)
                for key in ("updates", "auto_apply"):
                    self.assertEqual(other.cfg[key], reopened.cfg[key], key)
                    self.assertEqual(changes.get(key, False), reopened.cfg[key])

    def test_two_step_repair_needs_separate_audio_and_install_consent(self):
        for bad_audio in (True, "broken"):
            with self.subTest(audio=bad_audio):
                self.db.save({"history": True, "audio": True, "updates": True, "auto_apply": True})
                self.pref("days", "broken")
                self.pref("audio", bad_audio)
                self.pref("update_source", None)
                first = self.open(self.home)
                with self.assertRaises(ValueError):
                    first.save({"history": True})
                with self.assertRaises(ValueError):
                    first.save({"updates": True})
                first.save({"days": 0, "update_source": "test-channel"})
                second = self.open(self.home)
                self.assertFalse(any(second.cfg[k] for k in ("history", "audio", "updates", "auto_apply")))
                second.save({"history": True, "updates": True})
                third = self.open(self.home)
                self.assertTrue(third.cfg["history"] and third.cfg["updates"])
                self.assertFalse(third.cfg["audio"] or third.cfg["auto_apply"])
                third.save({"audio": True, "auto_apply": True})
                fourth = self.open(self.home)
                self.assertTrue(fourth.cfg["audio"] and fourth.cfg["auto_apply"])

    def test_repair_only_invalid_updates_keeps_auto_install_disabled(self):
        self.db.save({"updates": True, "auto_apply": True})
        self.pref("updates", "broken")
        other = self.open(self.home)
        self.assertFalse(other.cfg["updates"] or other.cfg["auto_apply"])
        other.save({"updates": True})
        reopened = self.open(self.home)
        self.assertTrue(reopened.cfg["updates"])
        self.assertFalse(reopened.cfg["auto_apply"])

    def test_repair_rollback_preserves_original_rows(self):
        self.db.save({"history": True, "audio": True, "updates": True, "auto_apply": True})
        self.pref("history", "damaged")
        self.pref("update_source", None)
        other = self.open(self.home)
        snapshot = lambda: list(other.db.execute("SELECT key, hex(value) FROM prefs ORDER BY key"))
        initial = snapshot()

        def fail():
            raise OSError("synthetic")

        with self.assertRaises(OSError):
            other.save({"history": True, "update_source": "local"}, before_commit=fail)
        self.assertEqual(initial, snapshot())
        self.assertEqual(other.invalid_prefs, frozenset({"history", "update_source"}))
        self.assertFalse(other.cfg["history"] or other.cfg["updates"])
        other.save({"history": True, "audio": True})
        self.assertTrue(self.open(self.home).cfg["audio"])

    def test_database_encodings_and_non_latin_terms(self):
        for encoding in ("UTF-16LE", "UTF-16BE", "UTF-8"):
            path = self.home / encoding
            path.mkdir()
            conn = sqlite3.connect(path / "flow.sqlite")
            conn.execute(f"PRAGMA encoding='{encoding}'")
            conn.execute("CREATE TABLE probe (x TEXT)")
            conn.commit()
            conn.close()
            store = self.open(path)
            store.save({"mic": "Аудио · 🎧", "formats": {"chrome": ["verbatim"]}})
            store.put("snippet", [{"phrase": "имя", "value": "SayGoose 🪿"}])
            store.add("его имя", "Его имя", 1.0, "local", 12)
            reopened = self.open(path)
            self.assertEqual(reopened.cfg["mic"], "Аудио · 🎧")
            self.assertEqual(reopened.terms("snippet")[0]["value"], "SayGoose 🪿")
            self.assertEqual(reopened.records("ИМЯ")[0]["text"], "Его имя")
            self.assertEqual(reopened.stats(), (2, 120, 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
