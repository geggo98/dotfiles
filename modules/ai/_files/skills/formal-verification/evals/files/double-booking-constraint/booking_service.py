"""Booking endpoint of example-app. Runs in several pods behind one load balancer."""

from datetime import datetime

import psycopg


class RoomTaken(Exception):
    pass


def book_room(conn: psycopg.Connection, room_id: int, user: str,
              starts_at: datetime, ends_at: datetime) -> int:
    if ends_at <= starts_at:
        raise ValueError("end must be after start")
    with conn.transaction():
        cur = conn.execute(
            """
            SELECT count(*) FROM bookings
             WHERE room_id = %s
               AND starts_at < %s
               AND ends_at   > %s
            """,
            (room_id, ends_at, starts_at),
        )
        (overlapping,) = cur.fetchone()
        if overlapping:
            raise RoomTaken(f"room {room_id} is taken")
        cur = conn.execute(
            """
            INSERT INTO bookings (room_id, booked_by, starts_at, ends_at)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (room_id, user, starts_at, ends_at),
        )
        (booking_id,) = cur.fetchone()
        return booking_id
