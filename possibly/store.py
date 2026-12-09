"""SQLite append-only reference store; single writer, explicit render channel."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from .contract import ContractError, canonical, parse, identity, validate, check, ref

DDL = """
CREATE TABLE records (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK(kind IN ('source','frame','space','evidence','state','render')),
    payload BLOB NOT NULL
);
CREATE INDEX records_kind_seq ON records(kind,seq);
CREATE TRIGGER records_no_update BEFORE UPDATE ON records BEGIN
    SELECT RAISE(ABORT, 'append-only records');
END;
CREATE TRIGGER records_no_delete BEFORE DELETE ON records BEGIN
    SELECT RAISE(ABORT, 'append-only records');
END;
PRAGMA user_version=1;
"""
class Store:
    def __init__(self, path, *, readonly=False):
        self.readonly = readonly
        self.path = Path(path).resolve()
        self.db = sqlite3.connect(self.path.as_uri() + "?mode=ro" if readonly else str(self.path), uri=readonly, isolation_level=None, timeout=5)
        try:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA recursive_triggers=ON")
            if readonly:
                self.db.execute("PRAGMA query_only=ON")
            v = self.db.execute("PRAGMA user_version").fetchone()[0]
            if v == 0 and not readonly:
                check(not self.db.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall(), "unrecognized version-zero database")
                self.db.executescript("BEGIN IMMEDIATE;\n" + DDL + "\nCOMMIT;")
            else:
                check(v == 1, "unsupported store version")
            check(self.db.execute("PRAGMA user_version").fetchone()[0] == 1, "store migration failed")
            self._check_layout()
        except BaseException:
            self.db.close()
            raise

    def _check_layout(self):
        rows = dict(self.db.execute("SELECT name,sql FROM sqlite_master WHERE name IN ('records','records_no_update','records_no_delete')"))
        check(set(rows) == {"records", "records_no_update", "records_no_delete"}, "missing store integrity objects")
        # Exact DDL identity (SQLite stores SQL without the terminal semicolon).
        expected = {}
        for name in ("records", "records_no_update", "records_no_delete"):
            start = DDL.index("CREATE TABLE records " if name == "records" else "CREATE TRIGGER " + name + " ")
            end = DDL.index("\n);", start)+2 if name == "records" else DDL.index("\nEND;", start)+4
            expected[name] = DDL[start:end]
        check(rows == expected, "store integrity objects changed")

    def close(self):
        self.db.close()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.close()

    @contextmanager
    def _transaction(self):
        check(not self.readonly, "read-only store")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._check_layout()
            yield
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def get(self, rid):
        ref(rid)
        row = self.db.execute("SELECT kind,payload FROM records WHERE id=?", (rid,)).fetchone()
        if row is None:
            return None
        kind, raw = row
        record = parse(raw)
        check(canonical(record) == raw and identity(record) == rid and record.get("kind") == kind, "stored record integrity failure")
        return record

    def _append(self, record, *, render=False):
        check((record.get("kind") == "render") == render, "wrong write channel")
        rid = validate(record, self.get)
        raw = canonical(record)
        old = self.get(rid)
        if old is not None:
            check(canonical(old) == raw, "identity collision")
            return rid
        self.db.execute("INSERT INTO records(id,kind,payload) VALUES(?,?,?)", (rid,record["kind"],raw))
        return rid

    def append_many(self, records):
        """Ordered dependency batch; fully atomic or rollback."""
        with self._transaction():
            return [self._append(record) for record in records]

    def append(self, record):
        return self.append_many([record])[0]

    def append_render(self, record):
        with self._transaction():
            return self._append(record, render=True)

    def history(self, state_id):
        """Newest to oldest, preserving branches as independent snapshots."""
        visited = set()
        while state_id is not None:
            check(state_id not in visited, "cyclic history")
            visited.add(state_id)
            record = self.get(state_id)
            check(record is not None and record["kind"] == "state", "invalid state history")
            yield state_id, record
            state_id = record["body"]["parent_id"]

    def ids(self, kind=None):
        if kind is None:
            return [r[0] for r in self.db.execute("SELECT id FROM records ORDER BY seq")]
        return [r[0] for r in self.db.execute("SELECT id FROM records WHERE kind=? ORDER BY seq",(kind,))]

    def audit(self):
        """Revalidate canonical bytes, lineage, insertion order and SQLite integrity."""
        self._check_layout()
        check(self.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failure")
        seen = set()
        counts = {}
        for rid in self.ids():
            record = self.get(rid)
            def earlier(i):
                check(i in seen, "forward or missing reference")
                return self.get(i)
            check(validate(record, earlier) == rid, "record audit mismatch")
            seen.add(rid)
            k = record["kind"]
            counts[k] = counts.get(k, 0) + 1
        return {"records": len(seen), "kinds": counts}

class RenderReader:
    """Read-only snapshot view. Receipt submission is a separate trusted operation.

    Application boundary, not a sandbox for malicious local code.
    """
    def __init__(self, path):
        self._store = Store(path, readonly=True)
    def snapshot(self, rid):
        record = self._store.get(rid)
        check(record is not None and record["kind"] == "state", "state required")
        return {"state_id": rid, "state": record,
                "space": self._store.get(record["body"]["space_id"]),
                "evidence": [self._store.get(i) for i in record["body"]["evidence_ids"]]}
    def close(self):
        self._store.close()
