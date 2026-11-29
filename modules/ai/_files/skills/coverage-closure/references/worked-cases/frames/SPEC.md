# Frame format, version 1

A frame has these fields, in this order:

| Field | Size | Meaning |
|---|---|---|
| magic | 2 bytes | the ASCII bytes `FR` |
| kind | 1 byte | `1` = text, `2` = integer list |
| length N | 2 bytes | payload length, unsigned, big-endian |
| payload | N bytes | the content |
| crc | 4 bytes | CRC-32 of the payload, unsigned, big-endian |

The total length of a frame is exactly 9 + N bytes.

`parse_frame(data)` returns a dict:

- kind 1: `{"kind": "text", "value": <str>}`. The payload is UTF-8.
- kind 2: `{"kind": "ints", "value": <list of int>}`. The payload holds signed 32-bit integers,
  big-endian, four bytes each. N must be a multiple of 4.

`parse_frame` raises `FrameError` with these messages. It checks in this order:

1. fewer than 9 bytes, or wrong magic: `bad header`
2. total length is not 9 + N: `bad length`
3. CRC-32 of the payload differs from the crc field: `bad checksum`
4. kind 1 with a payload that is not valid UTF-8: `bad text`
5. kind 2 with N not a multiple of 4: `bad int list`
6. any other kind: `unknown kind`

Examples:

- `FR 01 0002 "hi" crc32("hi")` parses to `{"kind": "text", "value": "hi"}`.
- `FR 02 0008 00000001 FFFFFFFF crc32(payload)` parses to `{"kind": "ints", "value": [1, -1]}`.
