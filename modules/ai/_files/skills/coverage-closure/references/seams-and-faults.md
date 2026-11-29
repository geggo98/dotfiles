# Seams, Injected Faults and Forced Interleavings (Classes B and E)

Read this when a branch is reached only when a dependency fails (class B) or only under a particular order of concurrent steps (class E). How to design ports, adapters and fakes is the skill `testable-architecture`; this file covers only what closing one gap needs.

## Find the Smallest Seam

A seam is a place where a test can change what the code under test sees without editing that code. Look in this order and take the first that works:

1. **A parameter the code already takes**: a connection, a client, a clock, a file handle. Pass a wrapper around the real object.
2. **A factory or configuration value**: `sqlite3.connect(..., factory=...)`, an HTTP client's transport, a DI container binding.
3. **A real fault in the real dependency**: a second connection that holds a lock, a read-only directory, a port nobody listens on.
4. **A new seam in application code**: only as a separate step the user approved (SKILL.md, section Rules).

Prefer a recording wrapper around the real dependency to a mock: it passes every call through, only counts calls or releases a lock on cue, and never changes a result. It may subclass the dependency's type, as below, as long as it stays within those limits. `testable-architecture`, "Which Double: Real, Then Fake, Then Mock", ranks it rung 2, before a verified fake and a mock. The test asserts on the behaviour of the code under test, not on the wrapper (`testing`, section Never Bend the Test to the Code). The one allowed mock-style assertion is a call count the specification states, because then the count is the behaviour. Below, "retries exactly once" is such a count, so the test asserts two INSERTs; a count the specification does not state is an implementation detail.

## Example: Counting Wrapper Around a Real Connection

From `worked-cases/reservations/closure/test_reservations_gaps.py` (`classify-gaps.md`, case 3, which says how to run it on a scratch copy). The specification says: on `database is locked`, retry exactly once. Excerpt of a test file run on 2026-11-27 with Python 3.13 and pytest. The file has a second test, "second attempt also locked raises `Busy` after exactly two INSERTs". Both pass on the correct code; the `Busy` test fails on the retry-twice variant (`classify-gaps.md`, "Broken Variants").

```python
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
```

The lock is real: SQLite itself answers `database is locked`. The wrapper only decides *when* the lock goes away.

## Fail the N-th Call

For error paths behind a sequence of calls, use SQLite's loop. https://www.sqlite.org/testing.html §3.1 (read 2026-11-27): "the instrumented malloc is rigged to fail on the first allocation. … Then the time-to-failure counter on the instrumented malloc is increased by one and the test is repeated. The loop continues until the entire operation runs to completion without ever encountering a simulated OOM failure. Tests like this are run twice, once with the instrumented malloc set to fail only once, and again with the instrumented malloc set to fail continuously after the first failure." §3.2 applies the same loop to I/O errors through a rigged file system layer.

For application code:

1. Wrap the client (database, queue, cache, HTTP) so that call N raises the error the real client raises.
2. For N = 1, 2, … run the operation until it completes without reaching N.
3. Run the loop twice: fail once, then fail on every call from N on.
4. After each run, check the invariants the specification states (no half-written order, the message is still in the queue), the way SQLite runs `PRAGMA integrity_check`.
5. Each N that reaches a new branch is a gap closed; note N in the contribution note.

## Force an Interleaving (Class E)

Coverage does not see interleavings: a branch covered once in a lucky order is not tested. Use a scheduler that controls the order. State per language, checked 2026-11-27 against the projects' release pages:

| Language | Tool | What it does |
|---|---|---|
| Java, Kotlin | Lincheck 4.0 | model checking of concurrent operations; Kotlin coroutines |
| Java, Kotlin | Fray 0.9.2 | controlled concurrency testing, JUnit 5 `@FrayTest` |
| Scala | Lincheck, Fray on bytecode | unverified |
| Rust | loom 0.7.3 | explores the interleavings of a small test |
| Rust | shuttle 0.9.10 | randomised scheduler, scales to larger tests |
| Go | `testing/synctest` (Go 1.25) | fake clock and deterministic blocking; it does **not** explore interleavings |
| JavaScript, TypeScript | fast-check scheduler | reorders async tasks and promises |
| Python | blanket 1.0 | manual deterministic thread scheduling; no systematic explorer exists |
| Clojure | none | no Clojure-specific tool |

Sources: https://github.com/JetBrains/lincheck/releases, https://github.com/cmu-pasta/fray, https://github.com/awslabs/shuttle, https://pkg.go.dev/testing/synctest, https://fast-check.dev/docs/advanced/race-conditions/, https://bernat.tech/posts/blanket-deterministic-threading.

Without such a tool, force the one interleaving the branch needs with a barrier or a latch at the seam: the wrapper blocks call 1 until the other thread has done its step. Log the seed or the schedule, so that a failure can be replayed. A fairness test also needs a thread that arrives after the others are queued, and a test that can block needs a timeout (JUnit: `@Timeout`, with `SEPARATE_THREAD` where the code ignores interrupts): `testable-architecture`, `references/concurrency-and-environment.md`, sections "A Fairness Test Needs a Newcomer" and "Put a Timeout on Every Test That Can Block". If the branch needs a property over all interleavings rather than one order, write a model instead (`formal-verification`). If neither a scheduler from the table nor a seam can force the order, for example because it is decided inside a library type, no test can pin it: say so in the test comment, report the surviving mutant, and ask the user whether the property is a requirement.
