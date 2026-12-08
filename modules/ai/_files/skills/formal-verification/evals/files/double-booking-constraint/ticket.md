# PROJ-123: Room booked twice for the same slot

Reported by Alice (facilities): room "Harbour" had two bookings for Tuesday 14:00 to 15:00. Both
users got a confirmation. It happened twice this month, both times when two people booked within
the same second from the calendar widget.

## Rules for bookings

- Two bookings of the same room must never overlap in time.
- A booking that ends at 11:00 and another that starts at 11:00 in the same room do **not**
  overlap; back-to-back meetings are allowed.
- Bookings of different rooms never conflict.

## Notes

Bob (backend): the service already checks for overlap before the insert, see
`booking_service.py`. We'd like a solid argument that this can't happen again under concurrent
requests, not just another patch.
