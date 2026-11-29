import sqlite3


class Busy(Exception):
    pass


def reserve(conn, reservation_id, sku, qty):
    if qty < 1:
        raise ValueError("qty must be >= 1")
    for attempt in (1, 2):
        try:
            with conn:
                conn.execute(
                    "INSERT INTO reservations(id, sku, qty) VALUES (?, ?, ?)",
                    (reservation_id, sku, qty),
                )
            return "reserved"
        except sqlite3.IntegrityError:
            return "duplicate"
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc):
                raise
            if attempt == 2:
                raise Busy("database is locked") from exc
    raise AssertionError("unreachable")  # the loop always returns or raises
