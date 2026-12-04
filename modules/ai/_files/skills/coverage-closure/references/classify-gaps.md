# Classifying a Gap: Three Worked Cases

Read this when you are unsure which class an uncovered decision belongs to, or want to see a classification, a finished test and the measured coverage change. The questions behind each class are in SKILL.md.

The cases are the three Python modules of the trial run (`trial-run.md`). Each ships in `worked-cases/<case>/` with `SPEC.md` (the specification the expected values come from), `src/` (the module), `tests/` (the starting suite) and `closure/` (the tests written to close the gaps, with their notes). The installed skill may be read-only, and nothing may be left behind in it, so copy the case to a scratch directory and run it there. Replace `<skill>` with this skill's directory and `<case>` with `frames`, `discounts` or `reservations`:

```zsh
cp -R <skill>/references/worked-cases/<case> "$TMPDIR/<case>" && cd "$TMPDIR/<case>"
PYTHONDONTWRITEBYTECODE=1 uv run --quiet --no-project --python 3.13 --with pytest --with coverage python -m coverage run --branch -m pytest -q -p no:cacheprovider
uv run --quiet --no-project --python 3.13 --with coverage python -m coverage report -m --include='src/*'
```

That measures the starting suite. Append `tests closure` to the `coverage run` command (second line of the block) to include the closure tests, or `tests` plus one node, such as `tests closure/test_frames_gaps.py::test_text_frame_with_valid_checksum_is_parsed`, for one step. The first run fetches pytest and coverage (and Python 3.13, if uv has none) into the uv cache, so it needs network access. That fetch is allowed here, because the case is a scratch copy of this skill's own files; in a user's project, fetching a tool counts as installing it (`coverage`, "How to Measure"). Every coverage figure below was re-measured on the shipped files on 2026-11-28 with these commands (Python 3.13.17, pytest 9.2.0, coverage.py 7.17.3, uv 0.11.21). Line numbers locate missing lines in `src/` only. Delete the scratch copy afterwards.

## Broken Variants

The trial run also used a variant of each module that contradicts its `SPEC.md` on purpose. They are not shipped; make one on a scratch copy of the case directory, never in this skill. Checked on 2026-11-27: each edit makes the suite (`tests closure`) fail.

| Variant | File | Original | Changed |
|---|---|---|---|
| little-endian `frames` | `src/frames.py` | `list(struct.unpack(f">{length // 4}i", payload))` | `list(struct.unpack(f"<{length // 4}i", payload))` |
| round-up `discounts` | `src/discounts.py` | `return price_cents - price_cents * percent // 100` | `return price_cents - (price_cents * percent + 99) // 100` |
| retry-twice `reservations` (two lines) | `src/reservations.py` | `for attempt in (1, 2):` and `if attempt == 2:` | `for attempt in (1, 2, 3):` and `if attempt == 3:` |

Results: `frames` 1 failed, 4 passed (the integer test); `discounts` 1 failed, 4 passed (`test_ten_percent_off`, 999 cents at 10 % must cost 900); `reservations` 1 failed, 3 passed (the `Busy` test).

## Case 1: `worked-cases/frames`, Everything Behind a CRC-32 Gate (Class A)

`SPEC.md` defines a frame as magic `FR`, a kind byte (1 = text, 2 = list of signed 32-bit big-endian integers), a 2-byte big-endian payload length N, the payload, and the CRC-32 of the payload. `parse_frame` rejects a frame whose CRC-32 does not match. No starting test passes that gate: 38 %, lines 16–29 missing.

Classification: the path condition is "magic `FR`, total length 9 + N, CRC field equals CRC-32 of the payload". A legal input satisfies it, so class A. The input uses the published check value of CRC-32/ISO-HDLC, `0xCBF43926` for `"123456789"` (https://reveng.sourceforge.io/crc-catalogue/17plus.htm, read 2026-11-27), so it does not depend on the code under test.

```python
def test_text_frame_with_valid_checksum_is_parsed():
    # Coverage: frames.parse_frame, decision `zlib.crc32(payload) != crc` false,
    #   then `kind == 1` true and the UTF-8 decode succeeds. Criterion: branch.
    # Oracle: SPEC.md, "Frame format, version 1", field table and the kind 1 rule.
    # Input: payload "123456789" with its published CRC-32 check value 0xCBF43926
    #   (CRC-32/ISO-HDLC, https://reveng.sourceforge.io/crc-catalogue/17plus.htm).
    frame = b"FR" + bytes([1]) + (9).to_bytes(2, "big") + b"123456789" + bytes.fromhex("CBF43926")
    assert parse_frame(frame) == {"kind": "text", "value": "123456789"}
```

Result: 38 % → 62 %. The next gap was the integer branch: `test_int_list_frame_is_decoded_big_endian_and_signed` takes its payload and the expected `[1, -1]` from the `SPEC.md` example "`FR 02 0008 00000001 FFFFFFFF crc32(payload)`": 62 % → 78 %. A mutation from big-endian to little-endian (`>` to `<` in the `struct` format) makes it fail; recorded 2026-11-27 under the earlier rule (one mutation per condition).

**A red test with no coverage change is still a finding.** Against the little-endian variant ("Broken Variants" above), the complete coverage suite (`tests closure`) gives 1 failed, 4 passed. That is a diagnostic run (its figure: skill `coverage`, "Honesty Rules", exception to items 4 and 5), and its coverage does not change. Even so, the red test is the most important line of the report (SKILL.md, "A red suite"). The gating run deselects and names it (`--deselect closure/test_frames_gaps.py::test_int_list_frame_is_decoded_big_endian_and_signed`): 4 passed, 1 deselected, 62 %.

The CRC gate is also the standard fuzz blocker. Here its branches are closed by hand as class A; the skill `guided-fuzzing` uses the same module to show a fuzz plateau and the hand-over of the branches still left.

## Case 2: `worked-cases/discounts`, an `or` Chain and a Defensive Guard (MC/DC, Class C)

```python
def validate_percent(percent):
    if not isinstance(percent, int) or percent < 0 or percent > 100:
        raise ValueError("percent must be 0..100")
    return percent

def _apply(price_cents, percent):
    if percent > 100:  # cannot happen: validate_percent rejects it
        return 0
    return price_cents - price_cents * percent // 100
```

Start: 78 %, lines 3 and 9 missing.

**The `or` chain (class A, criterion MC/DC).** coverage.py `--branch` sees the line as one decision, so the independence pairs are the evidence. Against the all-false case `10` (already in the suite): `10.0` makes the first condition true alone, `-1` the second, `101` the third. Oracle: `SPEC.md`, "percent must be an `int` from 0 to 100", otherwise `ValueError("percent must be 0..100")`. Test: `closure/test_discounts_gaps.py`.

Result: 78 % → 89 %, line 9 missing. Three mutations, each removing or shifting one condition, each made one case fail; recorded 2026-11-27 under the earlier rule (one mutation per condition). Choose its mutants under the rule of 2026-12-02 (`testing`, "Mutations"); do not copy the count of three. In the trial run an agent without this skill wrote 25,351 cases for the same decision (observation of 2026-11-27, transcripts not kept, unverified).

**The guard in `_apply` (class C).** `_apply` has one caller, `discounted_price`, which passes the return value of `validate_percent`; that function returns only when `0 <= percent <= 100`. So `percent > 100` is false for every input through the public function. The proof: `prove-unreachable.md`. A direct call `_apply(1000, 150)` still returns `0`, so the guard protects the helper against a future caller: C, not D. Report it as "marked" once the user approved the marker, not as a coverage gain.

**A side finding.** `discounted_price(1000, True)` returns `990`, because `bool` is a subclass of `int` in Python. `SPEC.md` does not say whether `True` is an `int`. Report the specification gap and ask.

## Case 3: `worked-cases/reservations`, a Retry Behind a Lock and an Unreachable `raise` (Class B, Class C)

```python
for attempt in (1, 2):
    try:
        ...  # INSERT inside `with conn:`
        return "reserved"
    except sqlite3.IntegrityError:
        return "duplicate"
    except sqlite3.OperationalError as exc:
        if "locked" not in str(exc):
            raise
        if attempt == 2:
            raise Busy("database is locked") from exc
raise AssertionError("unreachable")  # the loop always returns or raises
```

Start: 52 %, lines 19–26 missing.

**The retry (class B).** The branch needs SQLite to answer `database is locked` on the first attempt and accept the second; a dependency must misbehave. Smallest seam: a subclass of the real `sqlite3.Connection` that counts INSERTs and runs a hook before each. A second connection holds `BEGIN EXCLUSIVE`, and the hook rolls it back before attempt 2. No mock. Tests: `closure/test_reservations_gaps.py` (retry succeeds; second attempt also locked raises `Busy` after exactly two INSERTs): 52 % → 81 %, missing lines 20, 23, 26 and the branches 11→26 and 22→23 (`report -m` shows only `BrPart 2`, two partially covered branches; the arcs are listed under `missing_branches` in `coverage json`). The `Busy` test fails on the retry-twice variant ("Broken Variants" above).

**One class C item: the loop exit and the `raise` after it.** Agents with this skill, re-running the case, classified it as class C (observation of 2026-11-27, transcripts not kept, unverified). The loop-exit edge 11→26 and the `raise AssertionError` it leads to are one gap: a `for` over the non-empty literal tuple `(1, 2)` has no zero-iteration outcome, and every iteration returns, raises or continues to attempt 2, which cannot continue. The edge has no code of its own; the marker goes on the `raise`, kept as defence against a future change of the tuple. With `# pragma: no cover` on that line in a scratch copy, coverage.py drops both the line and the edge 11→26 (88 %, `missing_branches` then holds only 22→23). Supercov does not honour the pragma, so report it as "marked", never as covered.

The next gaps are line 20, a duplicate id (class A), and line 23, a database error other than a lock (class B).
