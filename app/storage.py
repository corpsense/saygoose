"""Local data only. Call Store methods on its owner thread."""

from copy import deepcopy
import json
import os
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from channel import SOURCE

ROOT = Path(os.environ.get("FLOW_HOME", Path(os.environ["LOCALAPPDATA"]) / "FlowVoice"))
MODELS = ROOT / "models"
DEFAULTS = dict(
    theme="system",
    setup_id="",
    ui="en",
    background=True,
    startup=False,
    power="balanced",
    game=False,
    duck=True,
    reduction=50,
    updates=True,
    auto_apply=True,
    update_source=SOURCE,
    mic="",
    noise=True,
    gain=100,
    vad=40,
    language="auto",
    mixed=True,
    review=False,
    device="auto",
    model="turbo",
    profile="balanced",
    local=True,
    engine="local",
    cloud_model="gpt-4o-transcribe",
    edit="rules",
    first_case="upper",
    style="natural",
    prompt="",
    chat_model="gpt-4.1-mini",
    context=False,
    rules="{}",
    styles={},
    formats={},
    history=True,
    audio=False,
    days=30,
    hold="Ctrl+Win",
    toggle="F9",
    cancel="Esc",
    repeat="Ctrl+Shift+F8",
    position="bottom",
    size=100,
    motion=True,
    goose=True,
    goose_motion=True,
    sounds=False,
    baseline=40,
)


# Restrict only finite choices and bounded controls. Custom channels, shortcuts,
# cloud model names and prompts stay intact, including on an older app version.
_CHOICES = {
    "theme": ("system", "light", "dark"), "ui": ("ru", "en"),
    "power": ("eco", "balanced", "ready"), "device": ("auto", "cuda", "cpu"),
    "language": ("auto", "ru", "en"),
    "model": ("turbo", "small", "tiny", "gigaam-v4", "large-v3"),
    "profile": ("fast", "balanced", "accuracy"), "engine": ("local", "openai"),
    "edit": ("rules", "openai", "off"), "first_case": ("upper", "lower"),
    "style": ("natural", "chat", "mail", "code", "document", "prompt"),
    "position": ("bottom", "left", "right"),
}
_BOUNDS = {
    "days": (0, 3650), "baseline": (1, 300), "gain": (10, 300), "vad": (5, 95),
    "reduction": (10, 90), "size": (70, 170),
}


def _text(value):
    if not isinstance(value, str) or "\0" in value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _profiles(key, value):
    if key == "rules":
        if not isinstance(value, str):
            return None
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return None
    return value if isinstance(value, dict) else None


def _valid_profile(key, app, setting):
    if not _text(app) or not app.strip():
        return False
    if key == "styles":
        return setting in _CHOICES["style"]
    if key == "formats":
        return isinstance(setting, list) and all(_text(item) for item in setting)
    return _text(setting)


def _valid(key, value):
    if type(value) is not type(DEFAULTS[key]):
        return False
    if key in _CHOICES:
        return value in _CHOICES[key]
    if key in _BOUNDS:
        lo, hi = _BOUNDS[key]
        return lo <= value <= hi
    if key in ("styles", "formats", "rules"):
        profiles = _profiles(key, value)
        return profiles is not None and all(
            _valid_profile(key, app, entry) for app, entry in profiles.items()
        )
    return not isinstance(value, str) or _text(value)


def _decode_pref(value, encoding):
    # json.loads(bytes) guesses UTF-16/32 from NULs. A damaged UTF-8 "30"
    # could then become a valid "3" and erase 27 days of history on open.
    if not isinstance(value, bytes):
        return None
    try:
        return json.loads(value.decode(encoding))
    except (ValueError, RecursionError):
        return None


def _local_policy(cfg):
    if cfg["local"]:
        cfg["engine"] = "local"
        if cfg["edit"] == "openai":
            cfg["edit"] = "rules"


def word_count(text):
    return sum(any(c.isalnum() for c in token) for token in text.split())


def scope_apps(scope: str) -> set[str]:
    """An empty component in a scoped rule must never match disabled context."""
    return {
        name for part in scope.split(",")
        if (name := part.strip().casefold().removesuffix(".exe").strip())
    }


def _db_text(value):
    # A single malformed UTF-8 TEXT normally aborts iteration of the whole
    # cursor. Keep it distinguishable from any usable string, including "".
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return value


def _matcher(encoding):
    # SQLite's LIKE is not a Unicode casefold. Filter before materializing
    # rows or sorting timestamp ties. BLOB input allows per-record rejection
    # of broken text before SQLite tries to decode it for a Python callback.
    def contains(text, raw, needle):
        if text is None or raw is None:
            return False
        try:
            return needle in text.decode(encoding).casefold() or needle in raw.decode(encoding).casefold()
        except UnicodeDecodeError:
            return False

    return contains


# Windows local time conversion is bounded. Keep a day of timezone headroom.
# Durations below a microsecond cannot represent an audio sample. Zero is
# valid for older entries. Keep SQL aggregation independent of transcript size.
# Unary + keeps the broad safety bound off the date index so a whole-history
# sum uses a single scan. Actual period filters can still use the index.
_VALID_TIMING = """
    +at BETWEEN 0 AND 32503593600
    AND typeof(words)='integer' AND words BETWEEN 0 AND 1000000000
    AND (duration = 0 OR duration BETWEEN 0.000001 AND 31536000)
    AND elapsed BETWEEN 0 AND 31536000000
"""


def profile_language(root: Path) -> str:
    """Read only the UI preference while the running instance owns the profile."""
    path = root / "flow.sqlite"
    try:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)
        try:
            row = db.execute("SELECT value FROM prefs WHERE key='ui'").fetchone()
            if row and row[0] in ('"en"', '"ru"'):
                return json.loads(row[0])
        finally:
            db.close()
    except (sqlite3.Error, OSError):
        pass
    return DEFAULTS["ui"]


class Store:
    def __init__(self, path=ROOT):
        self.root = path
        path.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path / "flow.sqlite")
        try:
            self._open()
            # The GUI writes history on the insertion path. Prefer a prompt
            # warning to holding dictation for SQLite's multi-second default.
            self.db.execute("PRAGMA busy_timeout=180")
        except BaseException:
            self.db.close()
            raise

    def _open(self):
        self.db.row_factory = sqlite3.Row
        self.db.text_factory = _db_text
        self._stats_snapshot = None
        self._last_append = None
        self.db.executescript("""
        PRAGMA secure_delete=ON;
        CREATE TABLE IF NOT EXISTS prefs(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS terms(id INTEGER PRIMARY KEY, kind TEXT, phrase TEXT,
        value TEXT, scope TEXT, UNIQUE(kind,phrase,scope));
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, at REAL, raw TEXT,
        text TEXT, duration REAL, words INTEGER, engine TEXT, elapsed REAL, audio BLOB);
        CREATE INDEX IF NOT EXISTS recent ON history(at DESC);
        """)
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        encoding = self.db.execute("PRAGMA encoding").fetchone()[0]
        self.db.create_function("dictation_matches", 3, _matcher(encoding), deterministic=True)
        if version < 2:
            # 2.0.1 saved the Russian default even when the user never chose a language.
            # Only migrate once so a later manual selection remains authoritative.
            with self.db:
                self.db.execute(
                    "UPDATE prefs SET value=? WHERE key='language' AND value=?",
                    (json.dumps("auto"), json.dumps("ru")),
                )
                self.db.execute("PRAGMA user_version=2")
        if self.db.execute("PRAGMA user_version").fetchone()[0] < 3:
            # Older versions had no default update channel. Preserve custom channels.
            with self.db:
                source = self.db.execute(
                    "SELECT CASE WHEN typeof(value)='text' THEN CAST(value AS BLOB) END "
                    "FROM prefs WHERE key='update_source'"
                ).fetchone()
                if not source or _decode_pref(source[0], encoding) == "":
                    self.db.execute(
                        "DELETE FROM prefs WHERE key IN ('updates','auto_apply','update_source')"
                    )
                self.db.execute("PRAGMA user_version=3")
        if version < 4:
            # 2.6.1 and earlier could leave the Russian UI and Turbo implicit.
            with self.db:
                if version:
                    self.db.executemany(
                        "INSERT OR IGNORE INTO prefs VALUES(?,?)",
                        [("ui", json.dumps("ru")), ("model", json.dumps("turbo"))],
                    )
                self.db.execute("PRAGMA user_version=4")
        if version < 5:
            # 2.7–2.8 profiles could rely on the implicit Tiny default.
            with self.db:
                if version == 4:
                    self.db.execute(
                        "INSERT OR IGNORE INTO prefs VALUES(?,?)", ("model", json.dumps("tiny"))
                    )
                self.db.execute("PRAGMA user_version=5")
        # Default only missing settings. On corruption, keep the original bytes until
        # an explicit save. Never enable recording, networking or pruning by accident.
        self.cfg = deepcopy(DEFAULTS)
        invalid = set()
        # Fetch the payload before decoding it so one broken UTF-8 field cannot
        # prevent unrelated preferences and existing history from opening.
        bad_key = False
        present = set()
        for name, raw in self.db.execute(
            "SELECT CASE WHEN typeof(key)='text' THEN CAST(key AS BLOB) END, "
            "CASE WHEN typeof(value)='text' THEN CAST(value AS BLOB) END FROM prefs"
        ):
            try:
                key = name.decode(encoding) if name else ""
            except UnicodeDecodeError:
                key = ""
            if not key or not _text(key):
                bad_key = True
                continue
            if key not in DEFAULTS:
                continue
            present.add(key)
            value = _decode_pref(raw, encoding)
            if _valid(key, value):
                self.cfg[key] = value
            else:
                invalid.add(key)
                if key in ("styles", "formats", "rules"):
                    # Recover independent apps in memory only. Leave the key
                    # flagged so an unrelated preferences save can skip it.
                    profiles = _profiles(key, value)
                    if profiles is not None:
                        good = {
                            app: entry for app, entry in profiles.items()
                            if _valid_profile(key, app, entry)
                        }
                        self.cfg[key] = json.dumps(good, ensure_ascii=False) if key == "rules" else good
        if bad_key:
            # One unreadable name could be a missing opt-out or an unlimited
            # retention period. Preserve every row and honour explicit choices.
            invalid.update({"history", "days", "audio", "updates", "auto_apply", "local", "mic"} - present)
        self.invalid_prefs = frozenset(invalid)
        if "mic" in invalid:
            # Empty selects the system input. A damaged choice must instead
            # remain unavailable until explicitly replaced in preferences.
            self.cfg["mic"] = "Выберите микрофон" if self.cfg["ui"] == "ru" else "Select a microphone"
        for key in invalid & {"history", "updates", "auto_apply"}:
            self.cfg[key] = False
        if "days" in invalid:
            # A guessed retention window could erase old records or keep new ones
            # longer than agreed. Pause new entries until the owner opts back in.
            self.cfg.update(days=0, history=False, audio=False)
        if "update_source" in invalid or "updates" in invalid:
            self.cfg.update(updates=False, auto_apply=False)
        if "history" in invalid:
            self.cfg["audio"] = False
        _local_policy(self.cfg)
        self.prune()

    def save(self, data, *, before_commit=None):
        values = {k: deepcopy(v) for k, v in data.items() if k in DEFAULTS}
        resume_without_days = (
            "days" in self.invalid_prefs and "days" not in values and values.get("history")
        )
        resume_without_source = (
            "update_source" in self.invalid_prefs and "update_source" not in values
            and (values.get("updates") or values.get("auto_apply"))
        )
        if resume_without_days or resume_without_source or not all(
            _valid(k, v) for k, v in values.items()
        ):
            raise ValueError("Invalid setting" if self.cfg["ui"] == "en" else "Некорректная настройка")
        proposed = {**self.cfg, **values}
        _local_policy(proposed)
        # Keep the three consent fields in sync with what was actually shown.
        # Old invalid rows must not re-enable a previous provider on restart.
        if values.keys() & {"local", "engine", "edit"}:
            values.update(local=proposed["local"], engine=proposed["engine"], edit=proposed["edit"])
        # A broken parent preference masks old consent flags in memory. When
        # repairing it, commit the visible choices too, not the hidden old flags.
        # Unrelated saves leave all affected rows untouched.
        repaired = self.invalid_prefs.intersection(values)
        if "days" in repaired:
            values["history"] = proposed["history"]
        if repaired & {"days", "history"}:
            values["audio"] = proposed["audio"]
        if "update_source" in repaired:
            values["updates"] = proposed["updates"]
        if repaired & {"updates", "update_source"}:
            values["auto_apply"] = proposed["auto_apply"]
        with self.db:
            self.db.executemany(
                "INSERT OR REPLACE INTO prefs VALUES(?,?)",
                [(k, json.dumps(v)) for k, v in values.items()],
            )
            self._prune(proposed["days"])
            if before_commit is not None:
                before_commit()
        self.cfg.update(values)
        self.invalid_prefs = self.invalid_prefs.difference(values)

    def expiring_count(self, days):
        """Preview a changed retention window without deleting records."""
        if not _valid("days", days):
            raise ValueError("Invalid retention")
        if not days:
            return 0
        return self.db.execute(
            "SELECT count(*) FROM history WHERE at >= 0 AND at < ?", (time.time() - 86400 * days,)
        ).fetchone()[0]

    def _prune(self, days):
        if not days:
            return 0
        return self.db.execute(
            "DELETE FROM history WHERE at >= 0 AND at < ?", (time.time() - 86400 * days,)
        ).rowcount

    def prune(self):
        with self.db:
            return self._prune(self.cfg["days"])

    def add(self, raw, text, duration, engine, elapsed, audio=None):
        if self.cfg["history"] is not True:
            return None
        at = time.time()
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO history VALUES(NULL,?,?,?,?,?,?,?,?)",
                (at, raw, text, duration, word_count(text), engine, elapsed,
                 audio if self.cfg["audio"] is True else None),
            )
        self._last_append = cursor.lastrowid
        return cursor.lastrowid, at

    def records(self, query="", limit=100, offset=0):
        if limit <= 0:
            return []
        sql = (
            "SELECT id,at,raw,text,duration,words,engine,elapsed,typeof(audio)='blob' "
            "FROM history WHERE "
        )
        args = ()
        if self.cfg["days"]:
            # The hourly purge can be delayed by sleep or a locked database.
            sql += "at>=? AND "
            args = (time.time() - self.cfg["days"] * 86400,)
        if query:
            if not _text(query):
                return []
            sql += "dictation_matches(CAST(text AS BLOB),CAST(raw AS BLOB),?) AND "
            args += (query.casefold(),)
        rows = self.db.execute(sql + _VALID_TIMING + " ORDER BY at DESC, id DESC", args)
        rows.row_factory = None
        records = []
        # Page over usable matches, not raw row numbers. No audio or unbounded
        # result list is materialized even when an entire page is damaged.
        for key, at, raw, text, duration, words, engine, elapsed, saved in rows:
            if not isinstance(text, str) or not isinstance(raw, str) or not isinstance(engine, str):
                continue
            if "\0" in text or "\0" in raw or "\0" in engine:
                continue
            if offset > 0:
                offset -= 1
                continue
            records.append(dict(id=key, at=at, raw=raw, text=text, duration=duration,
                                words=words, engine=engine, elapsed=elapsed, saved=saved))
            if len(records) == limit:
                break
        return records

    def stats(self, days: int = 0):
        today = date.today() if days else None
        # Only the last numeric aggregate is retained. Detect writes both
        # through this connection and from another instance. Never cache an
        # uncommitted value that could survive a rollback.
        version = self.db.execute("PRAGMA data_version").fetchone()[0]
        retention = self.cfg["days"]
        cutoff = time.time() - 86400 * retention if retention else 0
        key = (days, today, version, retention)
        changes = self.db.total_changes
        cached = self._stats_snapshot
        # A cached aggregate is valid up to the oldest record's deadline.
        # Also invalidate on backwards wall-clock adjustments.
        same = (not self.db.in_transaction and cached is not None and cached[0] == key
                and cached[3] <= cutoff <= cached[4])
        if same and changes == cached[1]:
            words, seconds = cached[2]
        else:
            sql = (
                "SELECT coalesce(sum(words),0),coalesce(sum(duration),0),min(at) "
                "FROM history WHERE " + _VALID_TIMING
            )
            args = ()
            if days:
                start = today - timedelta(days=days - 1)
                end = today + timedelta(days=1)
                args = tuple(datetime.combine(d, datetime.min.time()).timestamp() for d in (start, end))
                sql += " AND at >= ? AND at < ?"
            if retention:
                sql += " AND +at>=?"
                args += (cutoff,)
            # One successful dictation is the common change. Validate just
            # that row. Any other write or period change forces a full sum.
            append = same and self._last_append is not None and changes == cached[1] + 1
            if append:
                sql += " AND id=?"
                args += (self._last_append,)
            words, seconds, oldest = self.db.execute(sql, args).fetchone()
            if oldest is None:
                oldest = float("inf")
            if append:
                words += cached[2][0]
                seconds += cached[2][1]
                oldest = min(oldest, cached[4])
            if not self.db.in_transaction:
                self._stats_snapshot = key, changes, (words, seconds), cutoff, oldest
                self._last_append = None
        return (
            words,
            round(60 * words / seconds) if seconds else 0,
            max(0, round(words / self.cfg["baseline"] - seconds / 60)),
        )

    def terms(self, kind):
        result = []
        for row in self.db.execute("SELECT * FROM terms WHERE kind=? ORDER BY id DESC", (kind,)):
            phrase, value, scope = row["phrase"], row["value"], row["scope"]
            # In particular, NULL must never be treated like an explicitly
            # empty scope: that could activate a private snippet everywhere.
            if not (_text(phrase) and _text(value) and _text(scope)):
                continue
            if (not value.strip() or not all(p.strip() for p in phrase.split("|"))
                    or (scope and not scope_apps(scope))):
                continue
            result.append(dict(row))
        return result

    def put(self, kind, entries, *, merge: bool = False, previous=None):
        english = self.cfg["ui"] == "en"
        invalid = (
            "Check the pronunciation, replacement and app names."
            if english else "Проверьте произношение, замену и названия приложений."
        )
        with self.db:
            for e in entries:
                if not isinstance(e, dict):
                    raise ValueError(invalid)
                fields = [e.get(k, "") for k in ("phrase", "value", "scope")]
                if not all(_text(s) for s in fields):
                    raise ValueError(invalid)
                phrase, value, scope = (s.strip() for s in fields)
                if (
                    not value or not all(p.strip() for p in phrase.split("|"))
                    or (scope and not scope_apps(scope))
                ):
                    raise ValueError(invalid)
                # For a snippet, indentation and a trailing line break are data.
                if kind == "snippet":
                    value = fields[1]
                args = (phrase, value, scope.casefold(), kind)
                try:
                    if merge:
                        # Only a confirmed import can replace an existing entry.
                        # Ignore external IDs to keep other tables and snippets isolated.
                        self.db.execute(
                            "INSERT OR REPLACE INTO terms(phrase,value,scope,kind) VALUES(?,?,?,?)",
                            args,
                        )
                    elif "id" in e:
                        sql = "UPDATE terms SET phrase=?,value=?,scope=? WHERE kind=? AND id=?"
                        params = (*args, e["id"])
                        if previous is not None:
                            # A dialog can outlive an import or a recycled SQLite rowid.
                            if previous["id"] != e["id"] or previous["kind"] != kind:
                                raise ValueError(invalid)
                            sql += " AND phrase=? AND value=? AND scope=?"
                            params += (previous["phrase"], previous["value"], previous["scope"])
                        if not self.db.execute(sql, params).rowcount:
                            raise ValueError(
                                "Entry changed or removed. Reopen it before editing."
                                if english else "Запись изменена или удалена. Откройте её заново."
                            )
                    else:
                        self.db.execute(
                            "INSERT INTO terms(phrase,value,scope,kind) VALUES(?,?,?,?)", args
                        )
                except sqlite3.IntegrityError as exc:
                    raise ValueError(
                        "This pronunciation already exists for these apps. Edit the existing entry."
                        if english else "Такое произношение уже есть для этих приложений. Измените существующую запись."
                    ) from exc

    def delete(self, table, key=None):
        if table not in ("history", "terms"):
            raise ValueError(table)
        with self.db:
            if key is None:
                self.db.execute("DELETE FROM " + table)
            else:
                self.db.execute("DELETE FROM " + table + " WHERE id=?", (key,))

    def delete_term(self, kind, entry):
        with self.db:
            changed = self.db.execute(
                "DELETE FROM terms WHERE kind=? AND id=? AND phrase=? AND value=? AND scope=?",
                (kind, entry["id"], entry["phrase"], entry["value"], entry["scope"]),
            )
        return changed.rowcount == 1

    def _record_filter(self, key, at, expected, *, deleting=False):
        # An integer id may be reused, and an editor can finish after the view
        # was opened. Compare the displayed version in the same SQL statement.
        sql = " WHERE id=? AND at=?"
        args = (key, at)
        if expected is not None:
            sql += " AND text=?"
            args += (expected["text"],)
            if "raw" in expected:
                sql += " AND raw=?"
                args += (expected["raw"],)
        days = self.cfg["days"]
        if days and not deleting:
            sql += " AND at>=?"
            args += (time.time() - 86400 * days,)
        return sql, args

    def has_record(self, key, at, *, expected=None):
        where, args = self._record_filter(key, at, expected)
        return self.db.execute("SELECT 1 FROM history" + where, args).fetchone() is not None

    def delete_record(self, key, at, *, expected=None):
        where, args = self._record_filter(key, at, expected, deleting=True)
        with self.db:
            changed = self.db.execute("DELETE FROM history" + where, args)
        return changed.rowcount == 1

    def update_text(self, key, at, text, *, expected=None):
        where, args = self._record_filter(key, at, expected)
        with self.db:
            changed = self.db.execute(
                "UPDATE history SET text=?,words=?" + where, (text, word_count(text), *args)
            )
        return changed.rowcount == 1
