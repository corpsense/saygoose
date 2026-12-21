"""Local data only. Call Store methods on its owner thread."""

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


def word_count(text):
    return sum(any(c.isalnum() for c in token) for token in text.split())


def scope_apps(scope: str) -> set[str]:
    """An empty component in a scoped rule must never match disabled context."""
    return {
        name for part in scope.split(",")
        if (name := part.strip().casefold().removesuffix(".exe").strip())
    }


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
        self.db.row_factory = sqlite3.Row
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
                    "SELECT value FROM prefs WHERE key='update_source'"
                ).fetchone()
                if not source or not json.loads(source[0]):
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
        self.cfg = {
            **DEFAULTS,
            **{k: json.loads(v) for k, v in self.db.execute("SELECT * FROM prefs")},
        }
        self.prune()

    def save(self, data):
        with self.db:
            self.db.executemany(
                "INSERT OR REPLACE INTO prefs VALUES(?,?)",
                [(k, json.dumps(v)) for k, v in data.items() if k in DEFAULTS],
            )
        self.cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
        self.prune()

    def prune(self):
        if self.cfg["days"]:
            with self.db:
                self.db.execute(
                    "DELETE FROM history WHERE at < ?", (time.time() - 86400 * self.cfg["days"],)
                )

    def add(self, raw, text, duration, engine, elapsed, audio=None):
        if self.cfg["history"]:
            with self.db:
                self.db.execute(
                    "INSERT INTO history VALUES(NULL,?,?,?,?,?,?,?,?)",
                    (
                        time.time(),
                        raw,
                        text,
                        duration,
                        word_count(text),
                        engine,
                        elapsed,
                        audio if self.cfg["audio"] else None,
                    ),
                )

    def records(self, query="", limit=100, offset=0):
        rows = self.db.execute(
            "SELECT id,at,raw,text,duration,words,engine,elapsed,audio IS NOT NULL saved FROM history ORDER BY at DESC"
        )
        needle = query.casefold()
        from itertools import islice

        return list(
            islice(
                (
                    dict(r)
                    for r in rows
                    if not needle or needle in r["text"].casefold() or needle in r["raw"].casefold()
                ),
                offset,
                offset + limit,
            )
        )

    def stats(self, days: int = 0):
        sql = "SELECT coalesce(sum(words),0),coalesce(sum(duration),0) FROM history"
        args = ()
        if days:
            today = date.today()
            start = today - timedelta(days=days - 1)
            end = today + timedelta(days=1)
            args = tuple(datetime.combine(d, datetime.min.time()).timestamp() for d in (start, end))
            sql += " WHERE at >= ? AND at < ?"
        words, seconds = self.db.execute(sql, args).fetchone()
        return (
            words,
            round(60 * words / seconds) if seconds else 0,
            max(0, round(words / self.cfg["baseline"] - seconds / 60)),
        )

    def terms(self, kind):
        return [
            dict(r)
            for r in self.db.execute("SELECT * FROM terms WHERE kind=? ORDER BY id DESC", (kind,))
        ]

    def put(self, kind, entries, *, merge: bool = False):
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
                if any(not isinstance(s, str) or "\0" in s for s in fields):
                    raise ValueError(invalid)
                phrase, value, scope = (s.strip() for s in fields)
                if (
                    not value or not all(p.strip() for p in phrase.split("|"))
                    or (scope and not scope_apps(scope))
                ):
                    raise ValueError(invalid)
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
                        changed = self.db.execute(
                            "UPDATE terms SET phrase=?,value=?,scope=? WHERE kind=? AND id=?",
                            (*args, e["id"]),
                        )
                        if not changed.rowcount:
                            raise ValueError(invalid)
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

    def update_text(self, key, at, text):
        with self.db:
            self.db.execute(
                "UPDATE history SET text=?,words=? WHERE id=? AND at=?",
                (text, word_count(text), key, at),
            )
