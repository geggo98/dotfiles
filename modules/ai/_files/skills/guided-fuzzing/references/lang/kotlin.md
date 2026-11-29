# Kotlin

Read this when you fuzz Kotlin code; it holds only what differs from the general rules and from `java.md`.

## Tools (checked 2026-11-27)

- **Jazzer** works on Kotlin bytecode; everything in `java.md` applies, including `@FuzzTest` with JUnit 5.
- **kotlinx.fuzz** (JetBrains Research), a Jazzer-based Gradle plugin: release 1.0.0 (2025-04-09), last push 2025-11-13 (github.com/JetBrains-Research/kotlinx.fuzz). Slow activity; prefer plain Jazzer unless its Kotlin-specific mutators are needed. Not run while this skill was written.

## Minimal Harness

Not run: no Kotlin project was set up while this skill was written (2026-11-27).

```kotlin
import com.code_intelligence.jazzer.junit.FuzzTest

class FrameParserFuzzTest {
    @FuzzTest(maxDuration = "60s")
    fun parse(data: ByteArray) {
        try {
            FrameParser.parse(data)
        } catch (expected: FrameException) {
            // documented rejection
        }
    }
}
```

## Corpus Coverage

As in `java.md`. Kover (IntelliJ agent or JaCoCo) reads bytecode branches; Kotlin generates bytecode branches for `?.`, `!!` and `when` that have no visible source branch (`coverage`, `references/lang/kotlin.md`). Read uncovered branches against the source before you call one a blocker.

## Pitfalls

- Coroutines in the harness make it non-deterministic. Call the pure function, or run it with `runBlocking` on a single-threaded dispatcher.
- Kotlin `require` and `check` throw `IllegalArgumentException` and `IllegalStateException`. If the contract documents them as rejections, catch exactly those; otherwise each is a finding.
