# Lightweight Formal Methods: the Model as an Executable Oracle

Read this when a full proof or design model costs more than the question is worth, but a random test with hand-picked expectations is too weak.

## The Pattern From AWS ShardStore

Bornholt et al. validated ShardStore, a key-value storage node in Amazon S3, with "small executable specifications (1% of the implementation code)". A reference model is "an executable specification in Rust that provides the same interface as the component but using a simpler implementation", and "to check that the implementation satisfies the reference model specification, we use property-based testing" (SOSP 2021, sections 1, 3.2 and 4.1; their Figure 6 lists 450 lines of reference models against a 44,048-line implementation). Paper: https://cdn.amazon.science/77/5e/4a7c238f4ce890efdc325df83263/using-lightweight-formal-methods-to-validate-a-key-value-storage-node-in-amazon-s3-2.pdf, checked 2026-11-27.

Transferred:

1. Write the model from the specification: a map, a counter, a set. No I/O, no concurrency, obviously correct by reading.
2. Generate random sequences of operations, including environment actions: redeliver, crash, evict.
3. Apply each operation to the system under test and to the model. Compare results and observable state after every step.
4. On a mismatch, the library shrinks the sequence to a minimal one. Keep it as a regression test.

The model is the oracle. It is written from a source on the list in skill `coverage-closure`, section "Two Notes on Every Test", item "Oracle source", never from the code under test (SKILL.md, oracle rule). A model copied from the implementation agrees with every bug.

## Example: Idempotent Consumer With Hypothesis and SQLite

The system under test is a consumer with a dedup table and a conditional update. Environment action: the broker redelivers a message it already delivered. `DEDUP=0` injects the bug.

```python
"""Spec (example): each booking message carries an id; a redelivered message must not book twice;
confirmed bookings never exceed CAPACITY."""
import os, sqlite3
from hypothesis.stateful import Bundle, RuleBasedStateMachine, invariant, rule

CAPACITY = 3
DEDUP = os.environ.get("DEDUP", "1") == "1"

class Consumer:                                # system under test
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE seen (msg_id TEXT PRIMARY KEY)")
        self.db.execute("CREATE TABLE stock (sold INTEGER NOT NULL CHECK (sold <= %d))" % CAPACITY)
        self.db.execute("INSERT INTO stock VALUES (0)")
    def handle(self, msg_id):
        with self.db:
            if DEDUP:
                cur = self.db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (msg_id,))
                if cur.rowcount == 0:
                    return "duplicate"
            cur = self.db.execute("UPDATE stock SET sold = sold + 1 WHERE sold < ?", (CAPACITY,))
            return "booked" if cur.rowcount == 1 else "sold_out"
    def sold(self):
        return self.db.execute("SELECT sold FROM stock").fetchone()[0]

class Model:                                   # oracle, written from the spec
    def __init__(self):
        self.seen, self.sold = set(), 0
    def handle(self, msg_id):
        if msg_id in self.seen:
            return "duplicate"
        self.seen.add(msg_id)
        if self.sold < CAPACITY:
            self.sold += 1
            return "booked"
        return "sold_out"

class Delivery(RuleBasedStateMachine):
    delivered = Bundle("delivered")
    def __init__(self):
        super().__init__()
        self.sut, self.model, self.next_id = Consumer(), Model(), 0
    @rule(target=delivered)
    def deliver_new(self):
        self.next_id += 1
        msg_id = f"msg-{self.next_id:04d}"
        assert self.sut.handle(msg_id) == self.model.handle(msg_id)
        return msg_id
    @rule(msg_id=delivered)
    def redeliver(self, msg_id):               # at-least-once: the broker may deliver again
        assert self.sut.handle(msg_id) == self.model.handle(msg_id)
    @invariant()
    def same_stock(self):
        assert self.sut.sold() == self.model.sold <= CAPACITY

TestDelivery = Delivery.TestCase
```

Save it as `test_tickets_stateful.py`. Run on 2026-11-27 with Hypothesis 6.168.1 and Python 3.14 from nixpkgs, inside
`nix shell --impure --expr 'with import <nixpkgs> {}; python3.withPackages (p: [ p.hypothesis p.pytest ])' -c zsh`:

```text
$ python3 -I -m pytest -q -p no:cacheprovider test_tickets_stateful.py
1 passed in 1.85s
$ DEDUP=0 python3 -I -m pytest -q -p no:cacheprovider test_tickets_stateful.py
E       AssertionError: assert 'booked' == 'duplicate'
E       Failing test case:
E       state = Delivery()
E       delivered_0 = state.deliver_new()
E       state.redeliver(msg_id=delivered_0)
1 failed in 0.62s
```

The shrunk counterexample is two steps: deliver, redeliver. Run it in a scratch directory: Hypothesis writes its example database to `.hypothesis/` in the working directory, and Python writes `__pycache__/`. Measured on 2026-11-28 with the commands above: `python3 -I -B -m pytest …` left only `.hypothesis/`. `PYTHONDONTWRITEBYTECODE=1` has no effect here, because `-I` ignores `PYTHON*` variables.

## What This Does Not Show

- **Concurrency.** The operations run one after another. The atomicity of the conditional `UPDATE` under parallel sessions is a separate ledger row: run the same machine against the real engine with parallel sessions, or model the interleaving (`tools/tla-plus.md`).
- **The real engine.** SQLite stands in here. For production claims run the system under test against the same engine and version as production, for example in a container (skill `testing`).
- **Absence of bugs.** It is a test. It finds divergence; it proves nothing for the sequences it did not generate.

Libraries for JVM, JavaScript and Rust: `infra/conformance.md`.
