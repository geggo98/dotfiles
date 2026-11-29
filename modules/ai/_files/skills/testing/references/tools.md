# Testing Tools

Reference for the [`testing`](../SKILL.md) skill.
Use it to pick a tool for mutation testing or property-based testing,
and to know what that tool can and cannot see.

Tools change between releases.
Before you rely on a flag, a version or a counting rule,
check it against the tool's current documentation.
Versions below were checked on 2026-11-27.
This file is the one place for these versions; other files link here.
Branch-coverage and MC/DC tools per language: skill `coverage`, `references/lang/<language>.md`; fuzzers: skill `guided-fuzzing`, `references/lang/<language>.md`.

## Mutation Testing

A mutation tool makes small changes to the code under test
and runs the tests against each changed version (a mutant).
A mutant that no test catches shows a gap in the tests.
Markers for equivalent mutants and triage: [mutation.md](mutation.md); manual mutation: [manual-mutation.md](manual-mutation.md). Status checked on 2026-11-27 on each tool's release page or registry.

| Language | Tool | Status |
|---|---|---|
| Java | PIT | 1.30.2, 2026-11-05 (<https://github.com/hcoles/pitest/releases>); recipe below |
| Kotlin | PIT on the bytecode | works, but compiler-generated code gives "junk mutations which cannot be reproduced by mistakes in the source code"; the Arcmutate Kotlin plugin filters them and needs a licence (<https://docs.arcmutate.com/docs/kotlin.html>) |
| Scala | Stryker4s | v1.1.1, 2026-07-30 (<https://github.com/stryker-mutator/stryker4s/releases>) |
| JavaScript, TypeScript | StrykerJS | 10.1.1, 2026-10-23 (npm `@stryker-mutator/core`); recipe below |
| Python | mutmut | 3.8.1, 2026-10-28 (PyPI) |
| Python | cosmic-ray | 8.9.0, 2026-11-10 (PyPI) |
| Rust | cargo-mutants | 27.1.0, 2026-06-02 (<https://github.com/sourcefrog/cargo-mutants/releases>) |
| Go | gremlins | v0.6.0, 2025-12-06 (<https://github.com/go-gremlins/gremlins/releases>) |
| Go | go-mutesting (avito-tech fork) | v2.3.1, 2025-12-26 (<https://github.com/avito-tech/go-mutesting>) |
| Clojure | none established found | candidates, not evaluated: `mutant-test` 0.6.0 on Clojars (no date shown); `clj-mutate` (speclj only, no licence file in the repository) |

C and C++: not covered by this skill set; no mutation tool was checked.

**Supercov.** v4.29.0 (published 2026-11-23) adds `supercov mutants`. The pinned v4.28.0 does not have it. The nix-darwin repository adopts no tool version younger than 14 days, because malicious releases are typically pulled within hours to days and a release's age is the one signal an attacker cannot forge (`docs/supply-chain.md` in that repository; the pin is in `modules/supercov.nix`). 4.29.0 therefore becomes eligible on 2026-12-07; evaluate it then (skill `coverage`, `references/supercov.md`). Supercov's "assertion coverage" (`runs <id> assertions assess`) is a judgement of Jev, a hosted model, about whether a change would make a test fail. No mutated code runs, so it is not mutation testing and does not replace a tool above.

### PIT on a Gradle Build

Run on 2026-11-28 on a Gradle build with JUnit 6.1.3 and Java 25 (Zulu 25.0.3), PIT 1.30.2 with `pitest-junit5-plugin` 1.2.3, through an init script, so the project's build files stay unchanged. The run used real class and package names in place of the placeholders `<package>` and `<Class>`, and set `--jvmArgs -Xmx1g`:

```groovy
// pit.init.gradle; run: ./gradlew --no-build-cache --no-configuration-cache -I pit.init.gradle :engine:pitestRun
allprojects {
    if (path == ':engine') {
        configurations.create('pitestTool') { canBeConsumed = false }
        afterEvaluate {
            dependencies {
                pitestTool 'org.pitest:pitest-command-line:1.30.2'
                pitestTool 'org.pitest:pitest-junit5-plugin:1.2.3'
            }
            tasks.register('pitestRun', JavaExec) {
                dependsOn 'testClasses'
                classpath = configurations.pitestTool
                mainClass = 'org.pitest.mutationtest.commandline.MutationCoverageReport'
                doFirst {
                    def cp = sourceSets.test.runtimeClasspath.files.findAll { it.exists() }.join(',')
                    args = ['--reportDir', "${buildDir}/pit-reports", '--targetClasses', '<package>.<Class>',
                            '--targetTests', '<package>.*', '--sourceDirs', "${projectDir}/src/main/java",
                            '--classPath', cp, '--outputFormats', 'XML,CSV', '--threads', '2',
                            '--timestampedReports', 'false']
                }
            }
        }
    }
}
```

- **Two coordinates suffice.** Gradle resolves the rest: `pitest-entry`, `pitest`, ASM 9.11, `commons-text` 1.14.0 with `commons-lang3` 3.18.0, `pitest-html-report` and `jopt-simple` (`:engine:dependencies --configuration pitestTool`). A hand-assembled jar list without `commons-text` stops with `NoClassDefFoundError` (`StringEscapeUtils`), reported by a trial run, not reproduced here.
- **`--classPath` is comma-separated.** With `join(':')` the run failed: `PitHelpError: No mutations found. This probably means there is an issue with either the supplied classpath or filters.`, exit 1.
- **Scope decides NO_COVERAGE.** Same 454 mutants in two classes: `--targetTests` limited to three new test classes gave 121 killed, 92 survived, 241 no coverage (6 s of analysis); `<package>.*` (54 test classes) gave 416 killed, 1 timed out, 34 survived, 3 no coverage (4 min 58 s). So with a narrow `--targetTests`, NO_COVERAGE only means that those tests do not reach the mutant. Read the status column of `mutations.csv` (sixth field): KILLED and TIMED_OUT count as detected; triage SURVIVED and NO_COVERAGE ([mutation.md](mutation.md)).
- **Dependency verification.** A build with `gradle/verification-metadata.xml` rejects the new jars. Here the entries for them were 204 added lines. Add them with `./gradlew --write-verification-metadata sha256 <task>` in a fresh `GRADLE_USER_HOME` with `--no-build-cache` (global rule `gradle-no-build-cache.md`); Gradle marks generated checksums with an `origin` "Generated by Gradle" "to indicate they need review" (<https://docs.gradle.org/current/userguide/dependency_verification.html>, read 2026-11-28). Review the diff of every added entry before you commit it. Not run here: the metadata write itself, because it needs a network download.

### StrykerJS With Vitest

Run on 2026-11-28 on a TypeScript project with Vitest 5.0.5 and Node 24.22.1: StrykerJS 10.1.1 (published 2026-10-23, 36 days old) on one file gave 132 mutants, 113 killed, 2 timeouts, 17 survived, 0 without coverage, the same as a trial run on 2026-11-27.

1. Install without changing the project: `npm install --no-save --ignore-scripts @stryker-mutator/core@<v> @stryker-mutator/vitest-runner@<v>`, with an exact version at least 14 days old (check with `npm view @stryker-mutator/core time`). Remove it afterwards with `npm prune`.
2. Give Stryker its own Vitest config whose `test.include` lists only the tests of the mutated file. Write it with `defineConfig`, not `mergeConfig`: `mergeConfig({test:{include:['a.test.ts']}}, {test:{include:['b.test.ts']}})` returned `["a.test.ts","b.test.ts"]`, so the base list stays.
3. In the Stryker config set `"testRunner": "vitest"`, `"plugins": ["@stryker-mutator/vitest-runner"]`, `"mutate"` to one file, `"vitest": { "configFile": "<that config>", "related": false }`, and `tempDirName` and the JSON report path outside the project tree.

Origin of the steps: the trial run found that the full suite failed in Stryker's copy and that `vitest.dir` found no tests; not reproduced here. Check the options against <https://stryker-mutator.io/docs/stryker-js/vitest-runner/> before you rely on them.

## Property-Based Testing

A property-based test states a rule that must hold for all inputs.
The tool generates many inputs and shrinks a failing input
to a small counterexample.
Stateful tests with a model: [stateful-testing.md](stateful-testing.md).

| Language | Tool | Notes |
|---|---|---|
| Python | Hypothesis 6.170.22, 2026-11-27 | `target()` steers generation toward inputs that score high on a metric that you give. Stateful: `RuleBasedStateMachine`. HypoFuzz, a separate add-on (`pip install hypofuzz`, hypofuzz.com), runs Hypothesis tests as a coverage-guided fuzzer. |
| JVM (Java, Kotlin) | jqwik 1.10.2, 2026-10-10 | Generates edge cases in addition to random values. Stateful: `ActionChain`, still experimental. |
| Scala | ScalaCheck 1.20.0, 2026-08-27 | Stateful: `Commands`, also with parallel commands. |
| JavaScript, TypeScript | fast-check 4.11.0, 2026-11-21 | Stateful: `fc.commands` with `fc.modelRun`. |
| Rust | proptest 1.12.0 | Stateful: `proptest-state-machine` 0.9.0, 2026-10-10. |
| Go | rapid v1.3.0, 2026-04-30 | Stateful: `t.Repeat` with an action map. |
| Clojure | `org.clojure/test.check` 1.1.1, 2021-12-01 (Maven Central, checked 2026-11-28) | No stateful API; see [stateful-testing.md](stateful-testing.md). |

C and C++: not covered by this skill set; no property-based testing tool was checked.

The stateful APIs and their documentation: [stateful-testing.md](stateful-testing.md), section "Tools", which takes its versions from this table.
