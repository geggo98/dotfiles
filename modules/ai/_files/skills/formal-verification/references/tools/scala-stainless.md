# Stainless for Scala 3

Read this when the critical logic lives in Scala 3 and you want contracts proved in the same language, with persistence calls stated as assumed contracts.

## Install and Status

Stainless (EPFL, Apache 2.0) is not in nixpkgs (checked 2026-11-27). Releases ship from https://github.com/epfl-lara/stainless/releases; the latest is v0.11.0 of 2026-11-27. The README says it "does not support Scala 2 frontend anymore, only Scala 3.5.0 and later"; the last release with the Scala 2.13 frontend is v0.9.8.7 (checked 2026-11-27).

Every route needs JDK 21 or later (`nix shell nixpkgs#jdk21 -c …`). The release has a standalone archive per platform (`stainless-dotty-standalone-0.11.0-` plus `mac-arm64`, `mac-x64`, `linux` or `win`, `.zip`), with bundled Z3, cvc5 and Princess, and an sbt plugin (`sbt-stainless.zip`). The archive includes the native Z3 API only for Linux x64 and ARM64 (glibc 2.39 or later), macOS ARM64 and Windows x64; elsewhere Stainless falls back to the Z3 executable, and the README says to pass `--solvers=smt-z3`.

For releases after 0.10.5, the library (`ch.epfl.lara::stainless-library`) and the compiler plugin (`ch.epfl.lara:::stainless-dotty-plugin`) are also on Maven Central and work with any build tool (sbt, Scala CLI). The plugin needs the exact Scala version Stainless is built with, published under `ch.epfl.lara` (`scalaOrganization`; for 0.11.0 the release notes use `3.10.1-RC1-bin-20260903-e1f9361-NIGHTLY`). It reports failed verification conditions as warnings, not errors, so the build stays green: read the verification summary.

The archive is a third-party binary, and the Maven Central route downloads third-party artifacts too: ask the user first.

Not run: running the downloaded binary needs the user's approval, which was not given on 2026-11-27. The code below is unverified; run it before you rely on it.

## The Pattern

Pure domain logic carries `require` and `ensuring`. The repository call is `@extern`:

```scala
import stainless.annotation.*
import stainless.lang.*

object Booking:
  @extern
  def reserveIfAvailable(capacity: BigInt, sold: BigInt): BigInt = {
    ??? // JDBC call, not verified
  }.ensuring(res => (res == sold + 1 && sold < capacity) || res == sold)

  def sellOne(capacity: BigInt, sold: BigInt): BigInt = {
    require(0 <= sold && sold <= capacity)
    reserveIfAvailable(capacity, sold)
  }.ensuring(_ <= capacity)
```

Annotation meanings, from `annotations.scala` and the docs (checked 2026-11-27):

| Annotation | Meaning |
|---|---|
| `@extern` | "Only extract the contracts and replace the annotated function's body with a choose." Stainless does not read the body. |
| `@opaque` | "Don't unfold the function's body during verification." Callers see only the contract. |
| `@pure` | "Specify that the annotated function is pure, which will be checked." On an `@extern` method it says the arguments are not mutated; without it, Stainless assumes an extern method may mutate its arguments. |

Every `@extern` is a ledger row with the same check as a Dafny `{:extern}`: a test of the real repository call against the stated `ensuring` (`dafny.md`, `../infra/database.md`).

## Limits

- Stainless verifies a subset of Scala (see the docs for what it extracts). Keep the verified core free of framework types; the example uses `BigInt` to stay clear of machine-integer overflow.
- Scala 2 projects must stay on v0.9.8.7 or move the core to Scala 3.
- No example in this file has been run (above).

Sources, checked 2026-11-27 (README and release v0.11.0 rechecked 2026-11-28): https://github.com/epfl-lara/stainless (README), https://github.com/epfl-lara/stainless/releases/tag/v0.11.0, https://raw.githubusercontent.com/epfl-lara/stainless/main/frontends/library/stainless/annotation/annotations.scala, https://epfl-lara.github.io/stainless/wrap.html.
