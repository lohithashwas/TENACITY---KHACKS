"""Local audit trail. Events only in Wave 0 (no video or images are stored)."""
import json
import sqlite3
import threading
import time
import uuid


class Store:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute("CREATE TABLE IF NOT EXISTS events ("
                             "id INTEGER PRIMARY KEY, ts REAL, session TEXT, kind TEXT, payload TEXT)")
            self._db.commit()
        self.session = uuid.uuid4().hex[:12]

    def new_session(self):
        self.session = uuid.uuid4().hex[:12]
        return self.session

    def log(self, kind: str, payload: dict):
        with self._lock:
            self._db.execute("INSERT INTO events (ts, session, kind, payload) VALUES (?,?,?,?)",
                             (time.time(), self.session, kind, json.dumps(payload)))
            self._db.commit()

    def recent(self, n=50):
        with self._lock:
            rows = self._db.execute("SELECT ts, session, kind, payload FROM events "
                                    "ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        return [{"ts": r[0], "session": r[1], "kind": r[2], "payload": json.loads(r[3])} for r in rows]

    def session_events(self, session: str):
        with self._lock:
            rows = self._db.execute("SELECT ts, kind, payload FROM events WHERE session=? ORDER BY id", (session,)).fetchall()
        return [{"ts": r[0], "kind": r[1], "payload": json.loads(r[2])} for r in rows]
