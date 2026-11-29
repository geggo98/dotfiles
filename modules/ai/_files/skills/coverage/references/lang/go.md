# Go

Read this when you measure coverage of Go code.

## Tools

| Tool | Version, status | Criterion |
|---|---|---|
| `go test -cover` | part of the toolchain; current release go1.27.4 (2026-11-10, <https://go.dev/doc/devel/release>); go1.27.3 from nixpkgs was used here | statement only |
| gobco | v1.3.4 (2024-03-08) is the last release; commits until 2026-05-03 (checked 2026-11-28); <https://github.com/rillig/gobco> | condition coverage |
| Supercov via `+supercov` | 4.28.0 pinned, Go 1.22+ | line, statement, branch, MC/DC |

There is no branch coverage in the Go toolchain. Among the free tools checked, MC/DC comes only from Supercov, and the vendor shows no recorded Go MC/DC example (<https://supercov.com/docs/mcdc>, read 2026-11-27). The run below is one, made here.

## Commands

```zsh
go test -cover ./...
go test -coverprofile=c.out ./... && go tool cover -func=c.out
+supercov -- go test ./...
```

Supercov adds `-count=1` itself: "`go test` caches passing packages, and a cached package does not run, so it would record no coverage" (measured output).

## What Each Sees for `a && b`

Measured 2026-11-27 on `if signedIn && !expired { return true }` with the tests `(true, false)` and `(false, false)`, Supercov under `sandbox-exec` with all network denied (profile in `../supercov.md`, section "Measured Run"):

Condensed from the output, not pasted:

```text
go test -cover   coverage: 100.0% of statements
Supercov 4.28.0  C1 covered: signedIn
                 C2 MISSING: !expired (never false)
```

Statement coverage reports 100 % although no test had an expired session.

- **No default parameters, no `?.`** in Go. The equivalents are explicit `if x == nil` checks, which are ordinary branches.
- **Errors:** `if err != nil { return err }` is a branch; statement coverage shows it only if the body never ran.
- **`switch` without `default`:** the implicit fall-out is no statement, so statement coverage cannot show it.

## Pitfalls

- A cached test result records nothing. Use `-count=1` with your own coverage runs.
- `-coverpkg=./...` is needed to count code in packages other than the one under test.
- Fuzz corpus coverage: `-run=FuzzX -coverprofile` covers only `testdata/fuzz` (see skill `guided-fuzzing`).

## Report

`go tool cover -func=c.out` (per function), `go tool cover -html=c.out -o cover.html`. Supercov: `../supercov.md`.
