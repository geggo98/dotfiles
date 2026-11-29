import struct
import zlib


class FrameError(ValueError):
    pass


def parse_frame(data: bytes) -> dict:
    if len(data) < 9 or data[:2] != b"FR":
        raise FrameError("bad header")
    kind = data[2]
    (length,) = struct.unpack(">H", data[3:5])
    if len(data) != 9 + length:
        raise FrameError("bad length")
    payload = data[5 : 5 + length]
    (crc,) = struct.unpack(">I", data[5 + length :])
    if zlib.crc32(payload) != crc:
        raise FrameError("bad checksum")
    if kind == 1:
        try:
            return {"kind": "text", "value": payload.decode("utf-8")}
        except UnicodeDecodeError as exc:
            raise FrameError("bad text") from exc
    if kind == 2:
        if length % 4 != 0:
            raise FrameError("bad int list")
        return {"kind": "ints", "value": list(struct.unpack(f">{length // 4}i", payload))}
    raise FrameError("unknown kind")
