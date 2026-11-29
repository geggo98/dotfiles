# JavaScript and TypeScript

Read this when you measure coverage of JavaScript or TypeScript code.

## Tools

| Tool | Newest release when checked (not a version to install) | Criterion |
|---|---|---|
| Istanbul / nyc | nyc 18.0.0 (2026-02-22, npm) | statement, branch; `&&`, `\|\|`, `??` operands are branches (`binary-expr`) |
| Vitest coverage (V8 or Istanbul provider) | Vitest 5.1.2 (2026-11-25) | "Since `v3.2.0` Vitest has used AST based coverage remapping for V8 coverage, which produces identical coverage reports to Istanbul" (<https://vitest.dev/guide/coverage>) |
| Node's built-in `node --test --experimental-test-coverage` | Node 24.22.1 used here | line, branch, function |
| Supercov via `+supercov` | 4.28.0 pinned, Node 22+ | line, statement, branch, MC/DC, value paths (whether defaults, optional chains and logical assignments took each path) |

Among the free tools checked, MC/DC comes only from Supercov; the vendor shows a recorded JavaScript MC/DC example.

Use the coverage tool the project already has. A missing Vitest provider (`@vitest/coverage-v8` or `-istanbul`) has to match the installed Vitest exactly: `@vitest/coverage-v8` 5.1.2 declares the peer dependency `vitest: 5.1.2` (npm registry, read 2026-11-28). Do not install it yourself; ask the user to add it as a devDependency in the installed Vitest's version (`../wallaby.md`, "No Installs by the Agent", gives the cooldown rationale).

## Commands

```zsh
+supercov -- npm test
+supercov -- node --test
node --test --experimental-test-coverage
```

## What Each Sees for `a && b`

Measured 2026-11-27 on `if (signedIn && !expired) return true;` with the tests `(true, false)` and `(false, false)`:

Condensed from the output, not pasted:

```text
node --test --experimental-test-coverage   session.js | line 100.00 | branch 100.00
Supercov 4.28.0                            Branches 100.00% (2/2)   MC/DC 50.00% (1/2)
                                           C2 MISSING: !expired (never false)
```

Node's branch figure counts the `if`, not the operands. Istanbul's instrumenter turns a whole `&&`/`||`/`??` chain into one branch of type `binary-expr` and puts one counter on each operand ("leaf"): `this.cov.newBranch('binary-expr', …)` in `coverLogicalExpression`, <https://github.com/istanbuljs/istanbuljs/blob/main/packages/istanbul-lib-instrument/src/visitor.js>, read 2026-11-27. By default a counter counts evaluations, so Istanbul shows an operand that never ran, not one that never took a value. The instrumenter option `reportLogic` (default `false`) also counts truthy evaluations per operand (`bT`); nyc 18.0.0 does not pass it to the instrumenter (both read in the npm packages istanbul-lib-instrument 6.0.3 and nyc 18.0.0, 2026-11-28), and whether any report shows `bT` is unverified. In the example both operands ran in the first test, so Istanbul would not show the gap either (inference from the source; not run).

- **`?.` and `??`:** Istanbul counts `??` as a logical branch; Supercov measures "defaults, optional chains, logical assignments" as value paths (`supercov docs coverage-model`).
- **Default parameters:** Istanbul makes each `AssignmentPattern` a `default-arg` branch (`coverAssignmentPattern`, same source). V8 coverage is "Unable to detect uncovered `AssignmentPattern`'s if line is otherwise covered" (ast-v8-to-istanbul README, section "Limitations", <https://github.com/AriPerkkio/ast-v8-to-istanbul>, read 2026-11-28).
- **Exceptions:** the same README: V8 is "Unable to detect uncovered parts when block execution stops due to function throwing". Code after a call that throws can show as covered; its example is a `return` after `throws()`.

## Pitfalls

- Coverage of compiled output (`dist/`) instead of source: check source maps, or run on the TypeScript sources.
- Raw V8 coverage with c8 12.0.0 (2026-07-14): whether it sees operands is unverified.
- TypeScript through esbuild loses comments, and with them ignore hints. Vitest: write `/* v8 ignore next -- @preserve */`.

## Report

nyc: `--reporter=text --reporter=lcov` (LCov for `diff-cover`). Vitest: `coverage.reporter`. Supercov: `../supercov.md`.

## Wallaby (Optional, Licence-Gated)

Wallaby gives live per-test coverage, execution traces and runtime values of expressions without editing code. It is commercial. Use it only when the three conditions in `../wallaby.md`, section "When to Use It", hold (licence, installed CLI, telemetry asked about). `+supercov` and the runner's own coverage stay the default and the fallback.
