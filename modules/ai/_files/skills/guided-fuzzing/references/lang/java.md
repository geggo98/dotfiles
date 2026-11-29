# Java

Read this when you fuzz Java code; it holds only what differs from the general rules.

## Tool (checked 2026-11-27)

**Jazzer**, github.com/CodeIntelligenceTesting/jazzer: v0.30.0 (2026-02-24), not archived, commits up to 2026-11-27. Licence Apache-2.0 (repository LICENSE, read 2026-11-27). It is libFuzzer for the JVM and integrates with JUnit 5.9.0 or newer through the artifact `com.code-intelligence:jazzer-junit` on Maven Central. Get a JDK and a build tool for a trial with `nix-shell -p jdk maven` (or `gradle`); the dependency comes through the build. A Gradle build with `gradle/verification-metadata.xml` fails on the new artifacts until they have entries: write them with `./gradlew --no-build-cache --write-verification-metadata sha256 <task>` and review the diff (Gradle user guide, "Verifying Dependencies", read 2026-11-28). Never switch verification off to get past the error.

## Minimal Harness

Not run: no JVM project was set up while this skill was written (2026-11-27). The shape follows the Jazzer README (read 2026-11-27):

```java
import com.code_intelligence.jazzer.junit.FuzzTest;

class FrameParserFuzzTest {
    @FuzzTest(maxDuration = "60s")
    void parse(byte[] data) {
        try {
            FrameParser.parse(data);
        } catch (FrameException expected) {
            // documented rejection; any other exception is a finding
        }
    }
}
```

## Running with a Budget

- **Regression mode** (default): the test replays the inputs directory, like a unit test. This is the fast-suite replay.
- **Fuzzing mode**: `JAZZER_FUZZ=1 mvn test -Dtest=FrameParserFuzzTest` (README). Budget per test with `maxDuration` or the option `max_duration`; wrap the build in `gtimeout`.
- Typed parameters replace byte parsing: `@FuzzTest void parse(@NotNull String s, @InRange(min = 0, max = 4) int kind)` (docs/mutation-framework.md).
- For `-seed`, `-merge=1`, `-minimize_crash=1` and a memory limit, use the standalone driver: the README documents none of them for the JUnit route, and a trial on 2026-11-28 found them only in the driver.

## Standalone Driver

Run on 2026-11-28 with Jazzer 0.30.0 on JDK 25 (macOS arm64). The jar `com.code-intelligence:jazzer` has the main class `com.code_intelligence.jazzer.Jazzer`; the target is a class with `public static void fuzzerTestOneInput(byte[])`. This harness repairs the CRC before the call, and a raw twin target without the repair keeps "bad checksum" fuzzed (`references/blockers-and-plateaus.md`):

```java
import java.nio.ByteBuffer;
import java.util.zip.CRC32;

public class FrameRepairFuzzer {
    public static void fuzzerTestOneInput(byte[] data) {
        if (data.length >= 9 && data[0] == 'F' && data[1] == 'R') {
            int n = ByteBuffer.wrap(data, 3, 2).getShort() & 0xFFFF;
            if (data.length == 9 + n) {
                CRC32 crc = new CRC32();
                crc.update(data, 5, n);
                ByteBuffer.wrap(data, 5 + n, 4).putInt((int) crc.getValue());   // SPEC: CRC-32 of the payload
            }
        }
        try {
            FrameParser.parse(data);
        } catch (FrameException expected) {
            // documented rejection; any other exception is a finding
        }
    }
}
```

```zsh
CP="${JAZZER_JAR}:${JAZZER_API_JAR}:$PWD/classes"   # braces: in zsh, "$JA:classes" applies the :c modifier
mkdir -p corpus
gtimeout 120 java -Xmx512m -cp "$CP" com.code_intelligence.jazzer.Jazzer --target_class=FrameRepairFuzzer \
  --instrumentation_includes='FrameParser' -seed=1 -max_total_time=60 -timeout=5 -rss_limit_mb=2048 corpus
```

- **All classes go on the JVM `-cp`.** With only the Jazzer jars there and the classes in `--cp=`, the driver stopped with `ERROR: '<class>' not found on classpath`.
- **Always set `-Xmx`.** Without it, a target that allocated from a length field made libFuzzer stop with `out-of-memory (used: 2840Mb; limit: 2048Mb)` and write an empty input that did not reproduce under `-Xmx512m` (exit 0): the RSS limit counts heap the JVM had not yet collected. With `-Xmx512m`, Jazzer reported the real `java.lang.OutOfMemoryError` with its stack trace and a `DEDUP_TOKEN`.
- libFuzzer flags take one dash (`-seed`, `-dict`, `-merge=1`, `-minimize_crash=1`), Jazzer flags two.

## Corpus Coverage

- `--coverage_report=<file>` writes a text report per class, harness classes included; `--coverage_dump=<file>` writes JaCoCo exec data (docs/arguments-and-configuration-options.md; docs/advanced.md calls both deprecated in favour of the JaCoCo agent). Replay with `-runs=0 <corpus>`. Its counts are not those of the tool in `coverage`: report the corpus replayed under that tool.
- In JUnit regression mode, `JAZZER_COVERAGE=1` also replays the generated corpus, so a normal JaCoCo run of the test task measures it (README). JaCoCo counts each `&&` and `||` operand as its own branch (`coverage`, `references/lang/java.md`).

## Pitfalls

- Crashing inputs go to the inputs directory, the generated corpus to a separate directory. The README advises marking both as `binary` in `.gitattributes` if they are committed; commit only shrunk regression inputs.
- `--keep_going` (default 1) is the number of distinct findings after which Jazzer stops; `--keep_going=0` runs until another limit, and `--ignore=<token>,<token>` skips findings by `DEDUP_TOKEN` (docs/advanced.md, read 2026-11-28).
- A finding test for an `OutOfMemoryError` catches it and calls `fail(...)`: JUnit rethrows that error as unrecoverable (`UnrecoverableExceptions`, junit-platform-commons, read 2026-11-28), and in a trial on 2026-11-28 `assertThrows` let it end the Gradle test executor instead of failing the test.
- Fuzz Introspector has a JVM frontend.
- For runtime state while a harness hangs (thread dumps, JFR), use the skill `java-debug`.
