# Go

Read this when you fuzz Go code; it holds only what differs from the general rules.

## Tools (checked 2026-11-27)

- **`go test -fuzz`**, built into the toolchain (go.dev/doc/security/fuzz). Fuzz arguments are limited to primitive types, `string` and `[]byte`. No dictionary option, no custom mutator, **no comparison feedback**: in a normal build the comparison hooks are empty functions (`src/internal/fuzz/trace.go`, build constraint `!libfuzzer`, read in the Go 1.27.3 source on 2026-11-28). Put magic values and checksums into `f.Add` seeds or a harness that builds them. Obtained with `nix-shell -p go` (Go 1.27.3 on 2026-11-27).
- **gosentry** (Trail of Bits), a LibAFL-based fork of the Go toolchain with structure-aware inputs (structs, grammars): 0.4.1 (2026-08-26), github.com/trailofbits/gosentry. Not run while this skill was written.
- Fuzz Introspector has a Go frontend (`references/blockers-and-plateaus.md`).

## Minimal Harness and a Run with a Budget

```go
func FuzzParse(f *testing.F) {
	f.Add([]byte("FR\x01\x00\x02hi\xd8\x93\x2a\xac")) // SPEC.md, example 1: "hi" with crc32("hi")
	f.Fuzz(func(t *testing.T, data []byte) {
		_, _, _, err := Parse(data)
		if err != nil && !isSpecError(err) { // isSpecError: errors.Is against each error SPEC.md lists
			t.Fatalf("error outside SPEC.md: %v", err)
		}
	})
}
```

```zsh
export GOCACHE=$PWD/.gocache-run1          # scratch cache: the generated corpus lives here
gtimeout 120 go test -run='^$' -fuzz=FuzzParse -fuzztime=60s -parallel=4 .
```

`-fuzztime` also takes a count (`-fuzztime=1000000x`). `-parallel` workers make a run irreproducible; record the number.

## Corpus Coverage

The generated corpus is in `$GOCACHE/fuzz/<module path>/<FuzzName>/`; `go test -run=FuzzParse -coverprofile` replays only `testdata/fuzz/FuzzParse/`. Copy first:

```zsh
mkdir -p testdata/fuzz/FuzzParse && cp $GOCACHE/fuzz/example.com/frames/FuzzParse/* testdata/fuzz/FuzzParse/
gtimeout 120 go test -run=FuzzParse -coverprofile=cover.out . && go tool cover -func=cover.out | tail -1
perl -ne 'print if / 0$/' cover.out        # the uncovered blocks
```

Do this copy only in the scratch copy and delete `testdata/fuzz/FuzzParse/` afterwards: `go test` replays that directory on every run, and the files committed there are the shrunk findings only.

`go test -cover` measures statements only, no branches (`coverage`, `references/lang/go.md`).

## Worked Example (2026-11-27)

The frame parser of `coverage-closure`, `references/worked-cases/frames/`, ported to Go, shipped in [`../go-port/`](../go-port/) (build tag `fuzzbuild` for run 2; `FuzzBuilt` for run 3), 60 s per run, statement coverage in the normal build:

| Run | Executions | Corpus | Statements |
|---|---|---|---|
| 1: raw bytes, seed input from the specification | 20,483,358 | 7 | 94.7 %; the loop that decodes a non-empty integer list missed |
| 2: build tag `fuzzbuild` skips the CRC check | 20,469,051 | 49 | 94.7 % in the fuzz build, **63.2 %** in the normal build |
| 3: harness `FuzzBuilt(kind byte, payload []byte)` writes length and CRC | 17,033,456 | 54 | 84.2 % alone; **100 %** together with run 1 |

Run 1 passed the CRC for payload `FF FF` by luck, not by feedback: the CRC-32 of `FF FF` is `FF FF 00 00`, so the whole frame consists of the bytes `FF` and `00`, which the mutator's built-in values (-1, 0) write anyway (`src/internal/fuzz/mutator.go`). A run on 2026-11-28 found the same frame. It does not carry over to a longer payload. Run 1 stopped finding new inputs after 12 s (4.1 million executions). Run 2 shows the cost of a fuzz-build switch: its inputs carry wrong checksums and fail in the normal build. Run 3 needs run 1 beside it, because a harness that always writes a valid CRC never reaches the rejection branches. `FuzzBuilt` also checks the round trip against `SPEC.md`.

Runs 2 and 3 and the combined replay, each in its own scratch copy of `go-port/` (run on 2026-11-28, Go 1.27.3; one run each, and with no random seed a repeat can differ, so repeat before you call a plateau):

```zsh
export GOCACHE=$PWD/.gocache-run2
gtimeout 120 go test -tags=fuzzbuild -run='^$' -fuzz=FuzzParse -fuzztime=60s -parallel=4 .
# copy FuzzParse as above, then measure both builds:
gtimeout 120 go test -tags=fuzzbuild -run='^FuzzParse$' -coverprofile=fuzz.out .   # 94.7 %
gtimeout 120 go test -run='^FuzzParse$' -coverprofile=normal.out .                  # 63.2 %

export GOCACHE=$PWD/.gocache-run3
gtimeout 120 go test -run='^$' -fuzz=FuzzBuilt -fuzztime=60s -parallel=4 .
mkdir -p testdata/fuzz/FuzzBuilt && cp $GOCACHE/fuzz/example.com/frames/FuzzBuilt/* testdata/fuzz/FuzzBuilt/
# with the FuzzParse corpus of run 1 in testdata/fuzz/FuzzParse/:
gtimeout 120 go test -run='^(FuzzParse|FuzzBuilt)$' -coverprofile=cover.out .       # 100 %
```

`go test -fuzz` has no memory flag: record that, and rely on the outer `gtimeout` for the time limit.

## Pitfalls

- **`new interesting` counts corpus entries**, not coverage edges or statements. Measure with `-coverprofile`.
- **The progress line is batched.** In run 3 of the worked example the counter stood at 276,035 from second 3 to second 27, then jumped to 9 million. Do not call a plateau from it.
- A failing input is written to `testdata/fuzz/<FuzzName>/` and replays in every later `go test`. Commit it only after shrinking and checking it for real data.
