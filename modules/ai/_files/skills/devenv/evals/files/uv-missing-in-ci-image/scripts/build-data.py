#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml>=6.0"]
# ///
"""Merge the YAML files under content/ into one JSON file for the static site."""
import json
import pathlib
import sys

import yaml


def main() -> int:
    src = pathlib.Path("content")
    out = pathlib.Path("public/data.json")
    entries = {p.stem: yaml.safe_load(p.read_text()) for p in sorted(src.glob("*.yaml"))}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, sort_keys=True))
    print(f"wrote {len(entries)} entries to {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
