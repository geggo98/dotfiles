# Contract Tests: One Suite for the Fake and the Real Adapter

Read this when you write or review a fake, or when a test of the core passes on a fake and you need evidence that the fake behaves like the real system.

## The Pattern

1. The port documents its contract: inputs, results, errors, state changes. That text is the oracle for every test below.
2. One abstract test class checks the contract through the port only. A fixture supplies the implementation.
3. One subclass per implementation supplies the fixture: the real adapter (in a container when it is a server) and each fake.
4. A fault knob is a switch on the fake that makes a chosen call fail or misbehave: fail the N-th call (`coverage-closure`, `references/seams-and-faults.md`, section Fail the N-th Call), deliver a message twice. Fault knobs are not part of the contract run; the contract covers normal behaviour and the errors the port promises, such as a duplicate key.
5. Run the fake's subclass with the fast suite. Run the real adapter's subclass on every change to the adapter or the fake, and nightly, because the real system changes too (a new database version, a new driver).

Origin: Software Engineering at Google, chapter 13, defines contract tests as tests written against the API's public interface and run "against both the real implementation and the fake" (https://abseil.io/resources/swe-book/html/ch13.html, read 2026-11-27). Fowler's ContractTest runs the contract suite "periodically" against the real service and checks "the contract of external service calls, but not necessarily the exact data" (https://martinfowler.com/bliki/ContractTest.html, 2011-01-12, read 2026-11-27).
Rationale: the contract is checked in one place. A fake that drops a rule fails here, before a test of the core passes on it.
Limit: the suite proves only what it asserts. A rule the port does not document is not checked, so a test of the core must not depend on it.

**A port the test cannot control (a clock, a random source).** The fixture gets a second hook besides the factory: a method that makes the source move, for example `pass_time(n)`. The fake's subclass advances its counter by `n`; the real subclass waits until the real reading has moved by at least `n`, with a safety limit so that a broken clock fails instead of hanging. The suite then checks only what the platform documents for the real source: for a monotonic clock, that `later - earlier` is never negative (compare by subtraction, never the raw readings, as `lang/java.md` says), that elapsed time shows in that difference, and the unit (nanoseconds for `System.nanoTime()`). The oracle is the platform documentation, not the fake. Run on 2026-11-28 with JDK 23.0.2 (`java C.java`): a fake started at `Long.MAX_VALUE - 5` and moved by 10 gave `later - earlier` = 10, so the difference check passed and `later >= earlier` failed; `System.nanoTime()` across a 1 ms sleep passed both.

## Example (Python, Run)

Run on 2026-11-27, and again on 2026-11-28 with `--python 3.13` added, with Python 3.13.17, pytest 9.2.0 and uv 0.11.21, standard library otherwise; `--python 3.13` makes uv pick that interpreter instead of whichever it finds first. Three files in one directory.

`store.py`: the port, the real adapter, an honest fake and a dishonest one.

```python
"""Port, real adapter and fakes for reservations."""
import sqlite3
from typing import Protocol


class DuplicateReservation(Exception):
    pass


class ReservationStore(Protocol):
    """Contract: `add` stores a new reservation. If `reservation_id` already
    exists, `add` raises DuplicateReservation and leaves the stored one unchanged.
    `get` returns (sku, qty), or None for an unknown id."""

    def add(self, reservation_id: str, sku: str, qty: int) -> None: ...
    def get(self, reservation_id: str) -> tuple[str, int] | None: ...


class SqliteReservationStore:
    """Adapter: the real implementation."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        conn.execute("CREATE TABLE IF NOT EXISTS reservations("
                     "id TEXT PRIMARY KEY, sku TEXT NOT NULL, qty INTEGER NOT NULL)")

    def add(self, reservation_id, sku, qty):
        try:
            with self.conn:
                self.conn.execute("INSERT INTO reservations VALUES (?, ?, ?)",
                                  (reservation_id, sku, qty))
        except sqlite3.IntegrityError as e:
            raise DuplicateReservation(reservation_id) from e

    def get(self, reservation_id):
        row = self.conn.execute("SELECT sku, qty FROM reservations WHERE id = ?",
                                (reservation_id,)).fetchone()
        return None if row is None else (row[0], row[1])


class InMemoryReservationStore:
    """Verified fake: models the uniqueness rule of the contract."""

    def __init__(self):
        self.rows = {}

    def add(self, reservation_id, sku, qty):
        if reservation_id in self.rows:
            raise DuplicateReservation(reservation_id)
        self.rows[reservation_id] = (sku, qty)

    def get(self, reservation_id):
        return self.rows.get(reservation_id)


class DishonestReservationStore(InMemoryReservationStore):
    """Happy-path fake: overwrites instead of rejecting a duplicate."""

    def add(self, reservation_id, sku, qty):
        self.rows[reservation_id] = (sku, qty)
```

`test_contract.py`: the contract suite and the two honest implementations.

```python
import sqlite3

import pytest

from store import (DuplicateReservation, InMemoryReservationStore,
                   SqliteReservationStore)


class ReservationStoreContract:
    """One suite for every implementation of ReservationStore.
    Oracle: the docstring of store.ReservationStore (the port's contract)."""

    @pytest.fixture
    def store(self):
        raise NotImplementedError  # each subclass supplies one implementation

    def test_added_reservation_can_be_read(self, store):
        store.add("r-1", "sku-1", 2)
        assert store.get("r-1") == ("sku-1", 2)

    def test_unknown_id_reads_as_none(self, store):
        assert store.get("r-404") is None

    def test_duplicate_id_is_rejected_and_first_kept(self, store):
        store.add("r-1", "sku-1", 2)
        with pytest.raises(DuplicateReservation):
            store.add("r-1", "sku-9", 7)
        assert store.get("r-1") == ("sku-1", 2)


class TestSqliteStore(ReservationStoreContract):
    @pytest.fixture
    def store(self, tmp_path):
        conn = sqlite3.connect(tmp_path / "db.sqlite")
        yield SqliteReservationStore(conn)
        conn.close()


class TestInMemoryStore(ReservationStoreContract):
    @pytest.fixture
    def store(self):
        return InMemoryReservationStore()
```

`test_dishonest_demo.py`: for this demonstration only; a real project deletes such a fake.

```python
import pytest

from store import DishonestReservationStore
from test_contract import ReservationStoreContract


class TestDishonestStore(ReservationStoreContract):
    @pytest.fixture
    def store(self):
        return DishonestReservationStore()
```

The honest implementations pass (`-p no:cacheprovider` leaves no `.pytest_cache` behind):

```console
$ uv run --quiet --python 3.13 --no-project --with pytest python -m pytest -p no:cacheprovider -q test_contract.py
......                                                                   [100%]
6 passed in 0.01s
```

The dishonest fake fails on exactly the rule it drops (output shortened to the failure):

```console
$ uv run --quiet --python 3.13 --no-project --with pytest python -m pytest -p no:cacheprovider -q test_dishonest_demo.py
..F                                                                      [100%]
    def test_duplicate_id_is_rejected_and_first_kept(self, store):
        store.add("r-1", "sku-1", 2)
>       with pytest.raises(DuplicateReservation):
E       Failed: DID NOT RAISE DuplicateReservation
FAILED test_dishonest_demo.py::TestDishonestStore::test_duplicate_id_is_rejected_and_first_kept
1 failed, 2 passed in 0.01s
```

The suite also checks the real adapter. With `PRIMARY KEY` removed from the `CREATE TABLE` statement, `TestSqliteStore::test_duplicate_id_is_rejected_and_first_kept` failed in the same run setup (`1 failed, 5 passed`).

## Other Languages

The shape is the same everywhere: an abstract base class in JUnit 5 or Kotlin, a shared `describe` factory in Vitest or Jest, a function `func testStore(t *testing.T, newStore func() Store)` in Go, a generic test function in Rust. The language files under `lang/` name the tool for the real side.
