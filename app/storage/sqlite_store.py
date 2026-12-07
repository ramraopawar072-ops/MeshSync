"""One SQLite file per replica; atomic snapshots and clock recovery."""
import sqlite3
from pathlib import Path

from app.storage.snapshot import encode, decode


class NodeStore:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def path(self, node_id):
        return self.directory / f"node-{node_id}.sqlite3"

    def save(self, node):
        with sqlite3.connect(self.path(node.node_id)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("INSERT INTO state VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                       (encode(node),))

    def load(self, node_id):
        path = self.path(node_id)
        if not path.exists():
            return None
        with sqlite3.connect(path) as db:
            row = db.execute("SELECT payload FROM state WHERE id=1").fetchone()
        return decode(row[0], node_id) if row else None
