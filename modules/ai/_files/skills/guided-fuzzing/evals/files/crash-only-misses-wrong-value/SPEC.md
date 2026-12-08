# example-varint encoding, version 1

An integer from 0 to 2^63 - 1 is written in groups of 7 bits, least significant group first.
Each byte holds one group in its low 7 bits. Bit 7 (0x80) is set on every byte except the last.

- A decoder reads at most 9 bytes. A tenth byte with bit 7 set is the error `TooLong`.
- Input that ends while bit 7 is still set is the error `Truncated`.
- Empty input is the error `Empty`.
- A decoded value is never negative.

## Examples

| Bytes | Value |
|---|---|
| `00` | 0 |
| `7F` | 127 |
| `80 01` | 128 |
| `FF 01` | 255 |
| `FF 7F` | 16383 |
| `80 80 01` | 16384 |
