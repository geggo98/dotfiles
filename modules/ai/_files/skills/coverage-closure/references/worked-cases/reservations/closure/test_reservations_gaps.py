"""Tests that close coverage gaps in reservations.reserve (worked case 3 of classify-gaps.md)."""
import sqlite3

import pytest

from reservations import Busy, reserve


class RecordingConnection(sqlite3.Connection):
    """Real SQLite connection that counts INSERTs and runs a hook before each one."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.inserts = 0
        self.before_insert = lambda n: None

    def execute(self, sql, *args):
        if sql.lstrip().upper().startswith("INSERT"):
            self.inserts += 1
            self.before_insert(self.inserts)
        return super().execute(sql, *args)


@pytest.fixture
def locked_db(tmp_path):
    path = tmp_path / "db.sqlite"
    setup = sqlite3.connect(path)
    setup.execute("CREATE TABLE reservations(id TEXT PRIMARY KEY, sku TEXT, qty INTEGER)")
    setup.commit()
    setup.close()
    blocker = sqlite3.connect(path, isolation_level=None)
    blocker.execute("BEGIN EXCLUSIVE")  # holds the write lock until ROLLBACK
    conn = sqlite3.connect(path, timeout=0, factory=RecordingConnection)
    yield conn, blocker
    conn.close()
    blocker.close()


def test_retry_after_lock_released_reserves(locked_db):
    # Coverage: reservations.reserve, first attempt raises OperationalError "locked"
    #   with `attempt == 2` false, the loop continues, the second attempt succeeds.
    #   Criterion: branch. Seam: a counting subclass of the real connection,
    #   no mock; the hook releases the other connection's lock before attempt 2.
    # Oracle: SPEC.md, "Reservations": on "database is locked" retry exactly once,
    #   immediately; when the retry succeeds, return "reserved".
    conn, blocker = locked_db
    conn.before_insert = lambda n: blocker.execute("ROLLBACK") if n == 2 else None
    assert reserve(conn, "r-1", "sku-1", 2) == "reserved"
    assert conn.inserts == 2
    assert conn.execute("SELECT id, sku, qty FROM reservations").fetchall() == [("r-1", "sku-1", 2)]


def test_second_locked_attempt_raises_busy(locked_db):
    # Coverage: reservations.reserve, OperationalError "locked" with `attempt == 2` true.
    #   Criterion: branch.
    # Oracle: SPEC.md, "Reservations": when the second attempt is locked too, raise Busy;
    #   "exactly once" means two INSERT attempts in total.
    conn, _blocker = locked_db
    with pytest.raises(Busy):
        reserve(conn, "r-1", "sku-1", 2)
    assert conn.inserts == 2
