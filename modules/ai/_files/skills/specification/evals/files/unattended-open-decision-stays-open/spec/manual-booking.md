---
audience: user
kind: manual
lang: en
---

# Book and cancel a course

This chapter of the gym app manual tells you how to book a place in a course with a booking
credit and how to cancel it. All names, courses and times are invented.

## Goals and non-goals

- Goal: you book a place in a course in under 30 seconds.
- Goal: you always see how many booking credits you have left.
- Non-goal: waiting lists for full courses (deferred: next release).

Each month your membership gives you 8 booking credits. One place in one course costs one
credit. If you cancel at least two hours before the course starts, you get the credit back.

When I plan my week, I want to book my courses in advance, so I can be sure of a place.

## F-01 Book a place in a course

### Main success scenario

1. Alice has 8 credits left and opens the course "Spinning, Tuesday 18:00".
2. The app shows 12 free places of 20.
3. Alice taps "Book".
4. The app shows "Booked: Spinning, Tuesday 18:00" and 7 credits left.

### Extensions

- **2a** The course is full: the app shows "No free places" and no "Book" button → failure
- **3a** Alice has 0 credits: the app shows "No credits left this month" → failure

## F-02 Cancel a booking

### Main success scenario

1. On Monday at 09:00, Alice opens her booking "Spinning, Tuesday 18:00".
2. Alice taps "Cancel booking".
3. The app asks "Cancel this booking?" and Alice confirms.
4. The app shows "Cancelled" and 8 credits left.

### Extensions

- **3a** Alice does not confirm: the booking stays and the app shows it unchanged → failure
