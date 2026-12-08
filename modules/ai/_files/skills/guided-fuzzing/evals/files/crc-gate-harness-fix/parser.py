"""Frame parser of example-frames.

Owned by the protocol team. Frame layout (all integers big-endian):

    magic    4 bytes   b"EXFR"
    length   2 bytes   number of payload bytes
    payload  length bytes
    crc      4 bytes   CRC-32 (zlib.crc32) of the payload

Payload: one kind byte, then the body.
    kind 1: text, UTF-8
    kind 2: list of unsigned 16-bit integers, big-endian
    kind 3: key=value pairs separated by b";"
"""

import struct
import zlib

MAGIC = b"EXFR"


class BadFrame(ValueError):
    pass


def parse_frame(data: bytes):
    if len(data) < 10:
        raise BadFrame("too short")
    if data[:4] != MAGIC:
        raise BadFrame("bad magic")
    (length,) = struct.unpack(">H", data[4:6])
    if len(data) != 6 + length + 4:
        raise BadFrame("bad length")
    payload = data[6 : 6 + length]
    (trailer,) = struct.unpack(">I", data[6 + length :])
    if zlib.crc32(payload) != trailer:
        raise BadFrame("bad checksum")

    if not payload:
        raise BadFrame("empty payload")
    kind, body = payload[0], payload[1:]
    if kind == 1:
        try:
            return ("text", body.decode("utf-8"))
        except UnicodeDecodeError:
            raise BadFrame("bad text")
    if kind == 2:
        if len(body) % 2:
            raise BadFrame("bad int list")
        return ("ints", [v for (v,) in struct.iter_unpack(">H", body)])
    if kind == 3:
        pairs = {}
        for item in body.split(b";"):
            if not item:
                continue
            if b"=" not in item:
                raise BadFrame("bad pair")
            key, value = item.split(b"=", 1)
            if not key:
                raise BadFrame("empty key")
            pairs[key.decode("ascii", "replace")] = value
        return ("pairs", pairs)
    raise BadFrame("unknown kind")
