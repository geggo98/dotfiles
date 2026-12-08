-- example-app: meeting-room bookings (PostgreSQL 16)
-- Transactions run at the default isolation level, READ COMMITTED.

CREATE TABLE rooms (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL,
    capacity    integer NOT NULL
);

CREATE TABLE bookings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id     bigint NOT NULL REFERENCES rooms (id),
    booked_by   text NOT NULL,
    starts_at   timestamptz NOT NULL,
    ends_at     timestamptz NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX bookings_room_time ON bookings (room_id, starts_at);
