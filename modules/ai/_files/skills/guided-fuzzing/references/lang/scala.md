# Scala

Read this when you fuzz Scala code; it holds only what differs from the general rules and from `java.md`.

## Tools (checked 2026-11-27)

- **No Scala-specific coverage-guided fuzzer is maintained.** Jazzer runs on Scala bytecode with its generic JVM mutators (no Scala-specific mutators in docs/mutation-framework.md, read 2026-11-27). Typed `@FuzzTest` parameters cover Java types; Scala collections, case classes and `Option` need a conversion from bytes or Java types in the harness.
- **ScalaCheck** 1.20.0 (2026-08) generates property-based inputs, but without coverage guidance.

## Minimal Harness

Not run: no Scala project was set up while this skill was written (2026-11-27). Jazzer's JUnit 5 integration needs a JUnit 5 runner in sbt (for example the `sbt-jupiter-interface` plugin; unverified which version works with Jazzer). A harness with a static method for the standalone Jazzer driver avoids the runner:

```scala
object FrameParserFuzzer {
  def fuzzerTestOneInput(data: Array[Byte]): Unit =
    try FrameParser.parse(data)
    catch { case _: FrameException => () } // documented rejection
}
```

The method name `fuzzerTestOneInput` is the standalone Jazzer entry point (Jazzer README, read 2026-11-27).

## Corpus Coverage

Jazzer's `--coverage_dump` writes a JaCoCo exec file. scoverage measures statements and branches, but `&&` operands are not branches there (`coverage`, `references/lang/scala.md`). JaCoCo on Scala bytecode sees compiler-generated branches; read them against the source.

## Pitfalls

- Pattern matches compile to type tests and `MatchError`. An unmatched case is a finding when the input is within the contract.
- Lazy values and objects initialise once per JVM. State in them survives between inputs; reset it or keep it out of the harness path.
