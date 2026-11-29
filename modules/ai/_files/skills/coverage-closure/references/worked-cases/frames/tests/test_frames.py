import pytest

from frames import FrameError, parse_frame


def test_short_input_is_rejected():
    with pytest.raises(FrameError, match="bad header"):
        parse_frame(b"FR")


def test_wrong_magic_is_rejected():
    with pytest.raises(FrameError, match="bad header"):
        parse_frame(b"XX" + bytes(7))


def test_wrong_total_length_is_rejected():
    # the length field says 3 payload bytes, but only 1 follows
    with pytest.raises(FrameError, match="bad length"):
        parse_frame(b"FR" + bytes([1]) + (3).to_bytes(2, "big") + b"a" + bytes(4))
