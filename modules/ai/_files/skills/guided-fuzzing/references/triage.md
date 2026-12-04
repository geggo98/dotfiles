# Triage

Read this when a fuzz run reports a finding (crash, failed property, timeout, out-of-memory), to decide whether it is a bug, deduplicate and shrink it, and turn it into a regression test. "Worked example" means the runs in `blockers-and-plateaus.md`, section "Worked Example (2026-11-27)": a round-trip harness against a copy of the frame parser with a planted fault (signed `>i` decoding changed to unsigned `>I`), as in SKILL.md, section "The Oracle".

## Bug or Harness Bug

Decide first whose fault the finding is:

| Finding | Usually |
|---|---|
| An error type the contract does not list (Python `IndexError` from a parser that documents `FrameError`) | bug in the code |
| A failed property whose expectation comes from the specification | bug in the code, or a gap in the specification: ask |
| A failure inside the harness's own code (its encoder, its setup) | harness bug |
| A finding that needs an input the contract excludes (a size above the documented maximum) | harness bug: the harness must respect the contract |
| A finding that reproduces only together with an earlier input | shared state in the harness or the code (`references/harness-design.md`) |

Fix a harness bug in the harness, then run again with the same random seed. Never fix the code under test to silence a harness bug.

## Deduplicate

Many inputs reach the same fault. Group findings by the exception type and the innermost frame in the code under test, then keep the shortest input per group. Use the message only after removing quoted input: Python messages quote it (`invalid literal for int() with base 10: 'abc'`), and 500 random strings fed to `int()` gave 483 groups with the message and 1 without (run on 2026-11-28, `python3 -I`).

libFuzzer stops at the first crash; Jazzer's `--keep_going=N` collects N distinct findings (`references/lang/java.md`). To go on past a known finding with Atheris, catch the exception in the harness, write the shortest input per group to a findings directory, and return. Make that switchable, so a strict variant re-raises for minimising. Name every input class that the harness skips as hidden in the report, and keep the finding's own test red. Origin: a trial on 2026-11-28 had to write this harness itself.

## Minimise

Shrink the input before you read it:

- libFuzzer-based tools: `-minimize_crash=1 -exact_artifact_path=min-crash <crash-file>` with a time limit. The Atheris harness must be executable (`references/lang/python.md`). Worked example: the 2-byte crash `0a0a` could not be shrunk further: "failed to minimize beyond min-crash (2 bytes)".
- **The minimiser keeps any crash**, unless the output carries a `DEDUP_TOKEN` line to compare (Jazzer 0.30.0 printed one; Atheris 3.0.0 printed none for a Python exception). Run on 2026-11-28 with Atheris 3.0.0: a 62-byte input raising `KeyError` ("bug A") shrank to the 1-byte input `B`, which raises `ValueError` ("bug B"), with exit 0 and no warning. Replay the shrunk input and compare its group with the original's; if it differs, make the harness re-raise only the target group, or shrink by hand.
- `cargo fuzz tmin <target> <input>`; `go test -fuzz` shrinks a failing input itself and writes it to `testdata/fuzz/<FuzzName>/`.
- Byte shrinking does not shrink values. The worked example's 2 bytes decoded, through `FuzzedDataProvider`, to a list of ten copies of `-2**31`: the first byte chose the list, the second its length, and once its bytes ran out the provider returned the range minimum for each value (observed in the assertion message, 2026-11-27). One copy showed the fault; reduce such lists and strings by hand and check after each step that the finding remains.

## Into a Test

Every finding becomes a test in the fast suite (`testing`, `references/test-suites.md`). Write it as a readable test, not as an opaque byte file, when the input has structure.

- **Code you own:** the test fails before the fix and passes after it (gate in `testing`).
- **Code you were not asked to change:** the test stays red and goes into the report in the order of `testing`, `references/report-lines.md`, "Order of the Final Message"; gating runs deselect exactly the named red findings and name them (`coverage-closure`, section "The Loop", paragraph "A red suite").
- **JVM, `OutOfMemoryError`:** catch it and call `fail(...)`, or the runner dies instead of reporting a failure (`references/lang/java.md`, Pitfalls).

The test carries the two notes of `coverage-closure`, section "Two Notes on Every Test" (Rule set by the user on 2026-11-27). Specific to fuzzing: if the input reached a branch that was already covered, the test is a **regression pin** and says so in its criterion; it closes no gap. Name the harness that found the input and how it was shrunk.

```python
def test_int_list_keeps_the_sign_of_the_smallest_int32():
    # Coverage: frames.parse_frame, kind 2 branch: a list holding -2**31. Found by the round-trip
    #   fuzz harness, shrunk by hand from ten copies to one. Criterion: regression pin (nothing new covered).
    # Oracle: coverage-closure/references/worked-cases/frames/SPEC.md, "Frame format, version 1": kind 2 holds signed 32-bit integers, big-endian.
    payload = (-(2**31)).to_bytes(4, "big", signed=True)
    data = b"FR\x02" + len(payload).to_bytes(2, "big") + payload + zlib.crc32(payload).to_bytes(4, "big")
    assert parse_frame(data) == {"kind": "ints", "value": [-(2**31)]}
```

Run on 2026-11-27: passes against the parser in [`../../coverage-closure/references/worked-cases/frames/`](../../coverage-closure/references/worked-cases/frames/), fails against a copy with the planted fault (`>I` instead of `>i`). The checksum is computed in the test to build the input; it is not an expected value.

Keep shrunk binary inputs as binary files where structure does not help (a fuzzed blob); never commit the generated corpus. Replay them in the fast suite, as SQLite's fuzzcheck replays "a few thousand" historical cases on every `make test` (sqlite.org/testing.html, page dated 2026-04-21). Go replays `testdata/fuzz/<FuzzName>/` in every `go test` run; Jazzer's JUnit regression mode replays its inputs directory by default.

## Flaky Findings

A finding that does not reproduce on replay points to non-determinism: clock, random source, hash order, threads, or memory limits close to the edge. Replay ten times; if it fails only sometimes, find the source before you file the bug. A retry is not a fix (`testing`, "Deterministic Tests").

## Timeouts and Out-of-Memory

A timeout (`-timeout=N`) or an out-of-memory stop (`-rss_limit_mb=N`, `-malloc_limit_mb=N`) is a finding when the input is within the contract: quadratic parsing, an unbounded allocation from a length field, a regular expression with catastrophic backtracking. Set the limits from the requirement (for example "a frame of at most 64 KiB parses in under 10 ms"), not from what the code does today. If the input is outside the contract, the harness must reject it first. Limit: on a loaded machine, timeouts near the limit are noise; replay alone before you report.
