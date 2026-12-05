from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connect(self, write=False):
        connection = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                connection.execute("BEGIN IMMEDIATE")
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    def backup(self):
        folder = self.path.parent / "backups"
        folder.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ")
        target = folder / f"canivro-{stamp}-{uuid4().hex[:10]}.sqlite3"
        partial = target.with_suffix(".partial")
        try:
            copied = sqlite3.connect(partial)
            try:
                with self.connect() as source:
                    source.backup(copied)
                if copied.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Backup integrity check failed.")
            finally:
                copied.close()
            partial.replace(target)
            return target
        finally:
            partial.unlink(missing_ok=True)


def rows(db, sql, args=()):
    return [dict(row) for row in db.execute(sql, args)]


def audit(db, actor, action, detail):
    db.execute("INSERT INTO audit(actor,action,detail) VALUES(?,?,?)", (actor, action, str(detail)))
