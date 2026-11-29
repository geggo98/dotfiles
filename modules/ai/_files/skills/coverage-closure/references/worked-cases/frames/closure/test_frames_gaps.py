"""Tests that close coverage gaps in frames.parse_frame (worked case 1 of classify-gaps.md)."""
import zlib

from frames import parse_frame


def test_text_frame_with_valid_checksum_is_parsed():
    # Coverage: frames.parse_frame, decision `zlib.crc32(payload) != crc` false,
    #   then `kind == 1` true and the UTF-8 decode succeeds. Criterion: branch.
    # Oracle: SPEC.md, "Frame format, version 1", field table and the kind 1 rule.
    # Input: payload "123456789" with its published CRC-32 check value 0xCBF43926
    #   (CRC-32/ISO-HDLC, https://reveng.sourceforge.io/crc-catalogue/17plus.htm).
    frame = b"FR" + bytes([1]) + (9).to_bytes(2, "big") + b"123456789" + bytes.fromhex("CBF43926")
    assert parse_frame(frame) == {"kind": "text", "value": "123456789"}


def test_int_list_frame_is_decoded_big_endian_and_signed():
    # Coverage: frames.parse_frame, `kind == 2` true and `length % 4 != 0` false.
    #   Criterion: branch.
    # Oracle: SPEC.md, "Frame format, version 1", kind 2 rule and the second example
    #   (00000001 FFFFFFFF parses to [1, -1]).
    payload = bytes.fromhex("00000001FFFFFFFF")
    crc = zlib.crc32(payload)  # input construction only; the expected value is the spec's
    frame = b"FR" + bytes([2]) + (8).to_bytes(2, "big") + payload + crc.to_bytes(4, "big")
    assert parse_frame(frame) == {"kind": "ints", "value": [1, -1]}
