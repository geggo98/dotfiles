# Java

Read this when you measure coverage of Java code.

## Tools

| Tool | Version, status (checked 2026-11-27) | Criterion |
|---|---|---|
| JaCoCo | 0.8.16 (2026-10-24), <https://www.jacoco.org/jacoco/trunk/doc/changes.html> | instruction, line, branch on bytecode |
| Supercov via `+supercov` | 4.28.0 pinned, JDK 17+, Maven or Gradle | line, statement, branch, MC/DC on source |

Among the free tools checked, MC/DC comes only from Supercov, and the vendor shows no recorded Java MC/DC example. Check one decision by hand (`../criteria.md`). The commercial Testwell CTC++ lists MC/DC and has a Java add-on (<https://www.testwell.fi/ctcdesc.html>, read 2026-11-28; not evaluated).

## Commands

```zsh
SUPERCOV_SOURCE_ROOTS=engine/src/main/java +supercov -- ./gradlew --no-build-cache :engine:test
+supercov -- mvn test
./gradlew --no-build-cache --no-configuration-cache -I jacoco.init.gradle -PcoverageModules=engine \
  :engine:cleanTest :engine:test jacocoAggregateReport
```

Run 2026-11-28 on a public Gradle build with 10 modules (Gradle 9.8.2, JDK 25.0.3, `--offline` added): both Gradle forms exited 0; `mvn test` was not run. Build with `--no-build-cache`: a test task restored from the build cache runs nothing and records no coverage (origin: the user's global rule `gradle-no-build-cache.md`).

### JaCoCo Without Editing the Build

This init script adds JaCoCo 0.8.16 to every module with the `java` plugin, a report per module, and one report over the modules named in `-PcoverageModules` (default: all):

```groovy
// jacoco.init.gradle
allprojects {
    pluginManager.withPlugin('java') {
        apply plugin: 'jacoco'
        jacoco { toolVersion = '0.8.16' }
        tasks.named('jacocoTestReport') {
            reports { xml.required = true; csv.required = true; html.required = true }
        }
        tasks.named('test') { finalizedBy tasks.named('jacocoTestReport') }
    }
}
rootProject {
    apply plugin: 'jacoco'
    jacoco { toolVersion = '0.8.16' }
    def agg = tasks.register('jacocoAggregateReport', JacocoReport) {
        reports { xml.required = true; csv.required = true; html.required = false }
    }
    gradle.projectsEvaluated {
        agg.configure { r ->
            def only = (findProperty('coverageModules') ?: '').tokenize(',')
            subprojects.findAll { it.plugins.hasPlugin('java') && (only.isEmpty() || it.name in only) }.each { p ->
                r.sourceSets(p.sourceSets.main)
                r.executionData(p.tasks.withType(Test).collect { t -> t.extensions.getByType(JacocoTaskExtension).destinationFile }.findAll { it != null })
                r.mustRunAfter(p.tasks.withType(Test))
            }
            r.executionData.setFrom(r.executionData.filter { it.exists() })
        }
    }
}
```

What the runs showed:

- **Name the modules.** Without `-PcoverageModules`, the aggregate report depended on every module's classes, and the build failed compiling a module that needs a TypeScript toolchain. The runs used `--no-configuration-cache`; the script was not tried with the configuration cache.
- **Dependency verification.** With `gradle/verification-metadata.xml` present, the first run failed: "Dependency verification failed for configuration ':engine:jacocoAgent' … 4 artifacts failed verification". Adding `--write-verification-metadata sha256` to the same command passed and added five `org.jacoco` and four `org.ow2.asm` components. The artifacts came from the local Gradle cache; without them the first run needs Maven Central. The new entries are trust on first use: review them, and do not commit them without the user.
- **An up-to-date test task runs nothing.** Repeating `:engine:test` without `cleanTest` printed `:engine:test UP-TO-DATE` and `:engine:jacocoTestReport UP-TO-DATE`, so the report on disk is the earlier run's. Add `cleanTest` for a run you quote. A repeated `+supercov` run executed the tests again, because Supercov builds in its own copy under `.supercov/workspaces/`.
- **Per-class figures** come from the CSV report (`build/reports/jacoco/test/jacocoTestReport.csv` per module, `build/reports/jacoco/jacocoAggregateReport/jacocoAggregateReport.csv` for the aggregate):

```zsh
perl -F, -lane 'next if $. == 1; printf "%-12s branch %d/%d  line %d/%d\n", $F[2], $F[6], $F[5]+$F[6], $F[8], $F[7]+$F[8]' \
  engine/build/reports/jacoco/test/jacocoTestReport.csv
```

  It printed, for example, `Position     branch 313/330  line 458/465`. Supercov's per-file totals: `../supercov.md`, `runs <id> files --json`.

## Multi-Module Builds

- **Scope first.** Without `SUPERCOV_SOURCE_ROOTS`, Supercov counted all 10 modules for `:engine:test` and reported `Lines 4.12%`; with the engine's root, `96.86%` (`../supercov.md`, "Scope").
- **Tests of one module run code of another.** The aggregate report over the tablebase module's tests alone covered 239 of 530 branches of the engine module, yet the tablebase module's own report lists no engine class. Before you call a line uncovered, measure over every module whose tests can reach it: one `+supercov` command with all those test tasks and all their roots (run: `:engine:test :tablebase:test` with both roots; `runs latest files --group dir --depth 1` then gave engine 96.86 % and tablebase 49.53 % of lines), or the JaCoCo aggregate report above. In this build the union added nothing to the engine (501/530 branches both ways); in another it can.
- **Gate on the aggregated figure.** Quote a per-module figure only with its scope.
- Runs made by separate commands: Supercov's `merge` is documented as "Combine shards" (`+supercov docs cli`; not run here). Gradle's own `jacoco-report-aggregation` plugin aggregates reports "potentially spanning multiple Gradle projects" but needs a build-file change (<https://docs.gradle.org/9.8.2/userguide/jacoco_report_aggregation_plugin.html>, read 2026-11-28; not run here).

## What Each Sees

- **`a && b`:** "JaCoCo also calculates branch coverage for all if and switch statements" (<https://www.jacoco.org/jacoco/trunk/doc/counters.html>). javac compiles each operand of `&&` to its own conditional jump: for `if (a && b) return true;`, `javap -c` shows `1: ifeq 10` for `a` and `5: ifeq 10` for `b` (javac 23.0.2, measured 2026-11-27). JaCoCo counts two branches per jump, so the `if` shows 4 branches (JaCoCo not run). That is condition coverage of the jumps, not MC/DC.
- **Exceptions:** "exception handling is not considered as branches" (counters.html). An implicit `NullPointerException` path is invisible.
- **Pattern matching:** Supercov gives type-narrowing conditions such as `instanceof String s` no MC/DC obligation (<https://supercov.com/docs/supported-suites>, read 2026-11-27).

## Pitfalls

- Supercov drops condition coverage when tests run concurrently (JUnit parallel execution). Run the coverage suite serially, or report the gap.
- Supercov does not instrument modules resolved as jars, for example a sibling module consumed from a repository.
- JaCoCo's class-file excludes and `@Generated` do not apply to Supercov, which measures source files (vendor blog <https://supercov.com/blog/jacoco-exclude>). Use `SUPERCOV_SOURCE_ROOTS`.
- Lombok adds `@lombok.Generated` by default since 1.18.34 (<https://projectlombok.org/changelog>), and JaCoCo filters it. Compare figures across a Lombok upgrade with care: the vendor notes this "may result in accidentally increasing your test coverage percentage".

## Report

JaCoCo: `jacocoTestReport` with XML enabled (for `diff-cover`) and HTML. Supercov: `../supercov.md`.
