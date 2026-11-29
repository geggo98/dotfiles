# JavaScript and TypeScript

Read this when you fuzz JavaScript or TypeScript code; it holds only what differs from the general rules.

## Tool (checked 2026-11-27)

**Jazzer.js**, github.com/CodeIntelligenceTesting/jazzer.js: v4.0.0 (2026-04-15), not archived, npm package `@jazzer.js/core` 4.0.0 not deprecated. libFuzzer for Node.js, with a CLI and a Jest integration. Structure-aware input through `FuzzedDataProvider`; other structure-aware options are unverified. Fuzz Introspector has **no** JavaScript frontend. Obtain Node with `nix-shell -p nodejs`.

## Minimal Harness

Not run: no Node project was set up while this skill was written (2026-11-27). The shape follows the Jazzer.js documentation (read 2026-11-27):

```js
// fuzz/frames.fuzz.js
const { parseFrame, FrameError } = require("../src/frames");

module.exports.fuzz = function (data /* Buffer */) {
  try {
    parseFrame(data);
  } catch (e) {
    if (!(e instanceof FrameError)) throw e; // anything but the documented rejection is a finding
  }
};
```

```zsh
gtimeout 120 npx jazzer fuzz/frames.fuzz.js corpus -- -seed=1 -max_total_time=60 -timeout=5 -rss_limit_mb=2048
```

## Corpus Coverage

Option `coverage` (`--coverage`) writes a report through Istanbul reporters on exit. The documentation warns that a fuzzer stopped by hand may leave an incomplete report; replay the corpus once instead: `npx jazzer <fuzzTarget> --mode=regression --coverage <corpus directories> -- <libFuzzer parameters>` (docs/fuzz-settings.md and docs/fuzz-targets.md). Istanbul counts each `&&`, `||` and `??` operand as a branch (`coverage`, `references/lang/javascript-typescript.md`).

## Pitfalls

- **Async code**: an unawaited promise rejection escapes the harness. Make the fuzz function `async` and `await` the call.
- TypeScript needs a transpiling loader; fuzz the emitted JavaScript or use the Jest integration with the project's TypeScript setup.
- v4.0.0 added sanitizers for SSRF and `eval` (v4.0.0 release notes, read 2026-11-27); a finding from them is a security report, not a crash.
