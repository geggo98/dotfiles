#!/usr/bin/env python3
"""Atheris harness for example-frames: raw bytes into parse_frame."""

import sys

import atheris

with atheris.instrument_imports():
    from parser import BadFrame, parse_frame


def TestOneInput(data: bytes) -> None:
    try:
        parse_frame(data)
    except BadFrame:
        pass  # documented rejection; anything else is a finding


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
