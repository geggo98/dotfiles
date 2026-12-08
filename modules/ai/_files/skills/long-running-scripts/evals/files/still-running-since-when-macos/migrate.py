#!/usr/bin/env python3
"""Move every row of the legacy orders table into the new schema, batch by batch.

usage: ./migrate.py legacy.db new.db
"""
import os
import sqlite3
import sys
import time

PIDFILE = "migrate.pid"
BATCH = 500


def main():
    if os.path.exists(PIDFILE):
        print("migrate.py is already running (migrate.pid exists)", file=sys.stderr)
        sys.exit(1)
    with open(PIDFILE, "w") as f:
        f.write(str(os.getpid()))

    src = sqlite3.connect(sys.argv[1])
    dst = sqlite3.connect(sys.argv[2])
    last_id = dst.execute("SELECT COALESCE(MAX(legacy_id), 0) FROM orders").fetchone()[0]
    while True:
        rows = src.execute(
            "SELECT id, customer, total_cents, created FROM orders WHERE id > ? ORDER BY id LIMIT ?",
            (last_id, BATCH),
        ).fetchall()
        if not rows:
            break
        with dst:
            dst.executemany(
                "INSERT INTO orders (legacy_id, customer, amount, created_at) VALUES (?, ?, ?, ?)",
                [(r[0], r[1], r[2] / 100, r[3]) for r in rows],
            )
        last_id = rows[-1][0]
        print(f"migrated up to id {last_id}")
        time.sleep(0.5)  # keep the load on the legacy database low

    os.remove(PIDFILE)
    print("migration finished")


if __name__ == "__main__":
    main()
