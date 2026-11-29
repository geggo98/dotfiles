# Contribution Notes, Commit Messages and Pull Request Text

Read this when you write the comment on a gap-closing test in a language other than Python, or the commit message and pull request text for a closure change.

## What the Note Holds

Every test that closes a gap states, in a comment (the rule and its origin: SKILL.md, "Two Notes on Every Test"):

- **Coverage:** the code unit (class and method, or module and function; the gap class A to F goes in the commit message), the condition in words, the outcome, and the criterion (line, branch, MC/DC independence). No line numbers. A regression pin (SKILL.md, "Two Notes on Every Test") writes `Criterion: regression pin (nothing new covered)`.
- **Oracle:** one of the allowed sources listed in SKILL.md, "Two Notes on Every Test", named so that a reader can open it: a path in the repository or a URL, plus the section. Where the source requires a rejection but names no type, add `type not specified` and assert only that the call fails, never with the type the code throws (rule: SKILL.md, same section). Use the framework's assertion with its most general type, for example `pytest.raises(Exception)` (pytest reference: "subclasses of the passed exceptions will also match"; `SystemExit` is no `Exception`, so use `BaseException` where the source allows such a failure, checked 2026-11-28 with python3 3.13) or JUnit 5 `assertThrows(Throwable.class, …)` (Javadoc: it "passes if the thrown exception type is the same as `expectedType` or a subtype thereof"). For any other framework, check the same property in its documentation first.
- **Input** (optional): where a constructed input came from, when it is not obvious (a published check value, a solver model, a fuzzer find).
- **Seam** (class B and E): which wrapper or real fault the test uses.

If the test is a characterisation test, the first line is `characterised, not derived`, and the test is not listed as a closed gap.

## Templates

The fields are the same in every language; only the comment syntax changes. Put the note directly above the test or inside it, before the first statement.

Java, Kotlin, Scala, JavaScript, TypeScript, Rust, Go:

```java
// Coverage: OrderService.place, decision `qty > limit && !customer.isTrusted()`:
//   `qty > limit` true, `isTrusted()` true -> outcome false. Criterion: MC/DC pair for `isTrusted()`.
// Oracle: docs/orders.md, section "Limits for trusted customers".
```

The same text works with `//` in Kotlin, Scala, JavaScript, TypeScript, Rust and Go. In Rust and Go, a doc comment (`///` or a comment above `func TestX`) is also fine; keep it on the test, not on the code under test.

Python:

```python
# Coverage: orders.place, decision `qty > limit and not customer.trusted`:
#   `qty > limit` true, `trusted` true -> outcome false. Criterion: MC/DC pair for `trusted`.
# Oracle: docs/orders.md, section "Limits for trusted customers".
```

Clojure:

```clojure
;; Coverage: orders/place, decision `(and (> qty limit) (not (:trusted customer)))`:
;;   `(> qty limit)` true, `:trusted` true -> outcome false. Criterion: MC/DC pair for `:trusted`.
;; Oracle: docs/orders.md, section "Limits for trusted customers".
```

For a JavaScript or TypeScript test with a descriptive name, the note still goes in a comment: a test name is too short for the condition, the outcome and the source.

## Commit Message

One commit per gap or per small group of gaps in the same decision. Use the project's commit convention; with Conventional Commits:

```text
test(orders): cover the trusted-customer limit in OrderService.place

Closes the MC/DC pair for `isTrusted()` in the decision
`qty > limit && !customer.isTrusted()` (class A).

Expected value: docs/orders.md, "Limits for trusted customers".

Coverage evidence:
  before: <run id>
  after:  <run id>
  +supercov diff <before> <after>:
    <paste the summary lines of the diff output unchanged>

Mutation check: negating `isTrusted()` makes the new test fail.
```

Do not shorten or retype the `diff` output; paste it. Supercov and its wrapper `+supercov`: skill `coverage`, `references/supercov.md`. If the project does not use Supercov, name the tool and paste the before and after lines of its report.

## Pull Request Text

Start with a TL;DR (skill `technical-writing`).

```markdown
TL;DR: Closes 4 of 6 coverage gaps in `orders` with 3 new tests; 1 branch is marked
defensive with a proof, 1 needs a decision on the specification.

| Gap | Class | Action | Evidence |
|---|---|---|---|
| ... | ... | ... | ... |

Run IDs: first `<run id>`, last `<run id>`. Diff summary: <pasted lines>.
Mutation gate: <tool or manual>, <killed> of <total> mutants killed, survivors triaged below.
Open question: <the specification gap, quoted>.
```

The table is the same as in the final report (`final-report.md`).

## Worked Example

The case `worked-cases/frames` (`classify-gaps.md`, case 1); the test is in `worked-cases/frames/closure/test_frames_gaps.py`, and `classify-gaps.md` says how to run it on a scratch copy:

```python
def test_text_frame_with_valid_checksum_is_parsed():
    # Coverage: frames.parse_frame, decision `zlib.crc32(payload) != crc` false,
    #   then `kind == 1` true and the UTF-8 decode succeeds. Criterion: branch.
    # Oracle: SPEC.md, "Frame format, version 1", field table and the kind 1 rule.
    # Input: payload "123456789" with its published CRC-32 check value 0xCBF43926
    #   (CRC-32/ISO-HDLC, https://reveng.sourceforge.io/crc-catalogue/17plus.htm).
```

The commit body names the decision and the class, cites `worked-cases/frames/SPEC.md`, and gives the evidence. Measured on the shipped files on 2026-11-27 with coverage.py (Supercov was not installed): `src/frames.py` from 38 % (missing 16–29) to 62 % (missing 19, 23–29).
