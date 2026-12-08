# Stock specification

## Reservations

- `reserve(qty)` with `qty` of 0 or less raises `ValueError`.
- `reserve(qty)` with `qty` up to the available amount moves `qty` from available to reserved
  and returns True.
- `reserve(qty)` with `qty` greater than available returns False and changes nothing.

## Releases

- `release(qty)` moves `qty` from reserved back to available.
- `release(qty)` with `qty` greater than reserved raises `ValueError` and changes nothing.
