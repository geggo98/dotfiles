# Python

Read this when you fuzz Python code; it holds only what differs from the general rules.

## Tools (checked 2026-11-27)

- **Atheris** (libFuzzer for CPython), github.com/google/atheris. Latest 3.1.0 (2026-06-17) ships **only Linux x86_64 wheels and no source archive** (pypi.org/pypi/atheris/3.1.0/json). On macOS arm64, `uv` resolved 3.0.0 (2025-11-24) and built it from source with the Nix clang: `uv run --no-project --python 3.13 --with 'atheris==3.0.0' python harness.py …` worked on 2026-11-27.
- **HypoFuzz** 25.11.1 (2025-11-03, pypi.org/project/hypofuzz), repository last pushed 2026-05-15: runs existing Hypothesis tests coverage-guided; structure comes from the strategies. Not run while this skill was written.

## Minimal Harness and a Run with a Budget

```python
import sys
import atheris

with atheris.instrument_imports():   # instruments the modules imported inside the block
    from frames import FrameError, parse_frame

def TestOneInput(data: bytes) -> None:
    try:
        parse_frame(data)
    except FrameError:
        pass                          # documented rejection; anything else is a finding

if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
```

Crash-only: add a property (next section) before step 3 of the loop. The harness imports `frames` from `src/`, so every command below sets `PYTHONPATH=src`. libFuzzer exits 1 with `The required directory "corpus" does not exist` unless you create it. The first `uv run` needs network access to fetch atheris 3.0.0; outside Linux x86_64 it builds from the source archive and needs a C compiler (PyPI lists wheels only for manylinux x86_64, CPython 3.11 to 3.13; pypi.org/pypi/atheris/3.0.0/json, read 2026-11-28).

```zsh
mkdir -p corpus
PYTHONPATH=src gtimeout 120 uv run --no-project --python 3.13 --with 'atheris==3.0.0' \
  python fuzz/fuzz_raw.py corpus -seed=1 -max_total_time=60 -timeout=5 -rss_limit_mb=2048 -print_final_stats=1
```

## Round-Trip Harness

Run on 2026-11-28 with the commands above (`fuzz/fuzz_roundtrip.py`, `-seed=1`): no finding in 20 s against the worked-example parser; against a copy with `>I` planted for `>i`, the assertion failed after 13 executions on the 2-byte input `0a0a` (`references/triage.md`).

```python
#!/usr/bin/env -S uv run --quiet --no-project --python 3.13 --with atheris==3.0.0 python
# Oracle: SPEC.md, "Frame format, version 1": the field layout and the two return shapes.
import struct
import sys
import zlib

import atheris

with atheris.instrument_imports():
    from frames import parse_frame

def frame(kind: int, payload: bytes) -> bytes:   # encoder written from SPEC.md, not from the parser
    return (b"FR" + bytes([kind]) + struct.pack(">H", len(payload)) + payload
            + struct.pack(">I", zlib.crc32(payload)))

def TestOneInput(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    if fdp.ConsumeBool():
        text = fdp.ConsumeUnicodeNoSurrogates(64)
        assert parse_frame(frame(1, text.encode("utf-8"))) == {"kind": "text", "value": text}
    else:
        ints = fdp.ConsumeIntListInRange(fdp.ConsumeIntInRange(0, 16), -2**31, 2**31 - 1)
        payload = b"".join(struct.pack(">i", v) for v in ints)   # SPEC.md: signed, big-endian
        got = parse_frame(frame(2, payload))
        assert got == {"kind": "ints", "value": ints}, f"{ints} -> {got}"

if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
```

It builds only valid frames, so keep the raw harness for the rejection branches.

## Custom Mutator (CRC Repair)

Run on 2026-11-27 and again on 2026-11-28 (100 % with `-use_cmp=0` after 20 s); it removed the CRC blocker in the worked example (`references/blockers-and-plateaus.md`). Add it to the minimal harness; its `atheris.Setup` line replaces the one there:

```python
import struct, zlib                  # used by CustomMutator

def CustomMutator(data: bytes, max_size: int, seed: int) -> bytes:  # seed: a random number libFuzzer passes per call
    data = atheris.Mutate(data, max_size)
    if seed % 2 == 0 and len(data) >= 9 and data[:2] == b"FR":   # repair half, keep "bad checksum" reachable
        (length,) = struct.unpack(">H", data[3:5])
        if len(data) == 9 + length:
            payload = data[5 : 5 + length]
            data = data[: 5 + length] + struct.pack(">I", zlib.crc32(payload))
    return data

atheris.Setup(sys.argv, TestOneInput, custom_mutator=CustomMutator)
```

## Corpus Coverage

```zsh
N=$(ls corpus | wc -l)                 # with several corpus directories, count the files of all
PYTHONPATH=src gtimeout 120 uv run --no-project --python 3.13 --with 'atheris==3.0.0' --with coverage \
  python -m coverage run --branch --source=src fuzz/fuzz_raw.py -atheris_runs=$((N+1)) corpus &&
uv run --no-project --with coverage python -m coverage report -m
```

Without `PYTHONPATH=src` the replay fails with `ModuleNotFoundError: No module named 'frames'` and exit 1, and a `coverage report` run after it still exits 0 and prints 0 % (run on 2026-11-28, coverage.py 7.17.3). A 0 % report or "No data was collected" means the replay failed; the `&&` stops there.

`-atheris_runs=K` makes Atheris exit normally after K runs, so coverage.py can write its data; K = N + 1 as in the Atheris README (github.com/google/atheris, read 2026-11-27). Pass the **directory**. The README lists the files one by one (`corpus_dir/*`); with that form the run here exited 0 and coverage.py reported "No data to report" (measured 2026-11-27, coverage.py 7.17.3). A plain replay script without Atheris that calls the target on each file gave the same figures as the directory form. coverage.py does not see short-circuit operands within one line (`coverage`, `references/lang/python.md`).

## Pitfalls

- **`-merge=1` and `-minimize_crash=1` re-run `argv[0]`.** A script that is not executable makes the merge print `sh: fuzz/fuzz_raw.py: Permission denied` on every retry, add 0 files and exit 0. Give the harness a shebang and `chmod +x` it:
  `#!/usr/bin/env -S uv run --quiet --no-project --python 3.13 --with atheris==3.0.0 python`
- **Only modules imported inside `instrument_imports()` give feedback.** Import the code under test there, not before.
- **Execution counts are high for tiny targets.** The worked-example parser (`references/blockers-and-plateaus.md`) ran about 820,000 inputs per second; a realistic target runs orders of magnitude slower. Scale the plateau window to the measured rate.
- **Atheris stops at the first uncaught exception.** To go on past a known finding, see `references/triage.md`, section "Deduplicate".
- **Crash files land in the working directory** (`crash-<sha1>`); set `-artifact_prefix=` to a scratch directory.
