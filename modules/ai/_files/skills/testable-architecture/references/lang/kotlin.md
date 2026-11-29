# Kotlin

Read this for what differs from Java (`java.md` applies too) when the code uses coroutines or Arrow. Versions checked on Maven Central on 2026-11-27.

- **Virtual time:** `runTest` from kotlinx-coroutines-test 1.11.0 skips `delay` "by using virtual time". It does not skip delays elsewhere: "Delays in code that runs inside dispatchers that don't use a TestCoroutineScheduler don't get skipped", and the page's example shows a `withContext(Dispatchers.Default) { delay(5.seconds) }` taking about five real seconds (https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html).
- **Inject dispatchers.** The library docs ask that such code "allow mocking with a TestDispatcher using either dependency injection, a service locator, or a default parameter" (https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/). Pass a `CoroutineDispatcher` into the class; in the test use `StandardTestDispatcher(testScheduler)`, so all dispatchers share one virtual clock.
- **`Dispatchers.setMain`** changes the `Main` dispatcher "globally". Reset it in `@AfterTest`, and do not run such tests in parallel in one JVM.
- **`runTest` has a timeout** of 60 seconds of real time by default; a hanging fake shows up as that failure, not as a hang.
- **Typed errors:** Arrow's `Raise` (Arrow 2.3 stable, Maven Central) keeps the core pure and its failures in the type. Arrow 2.2 added a context-parameter form in `arrow.core.raise.context` and advises not to mix it with the extension form (https://arrow-kt.io/community/blog/2025/11/01/arrow-2-2). Arrow has no virtual clock; combine it with `runTest`.
- **Ports:** `fun interface` keeps a one-method port short, and a lambda is then a fake. Mocks: MockK 1.14.12, only on ports you own.
- **Interleavings:** Lincheck supports coroutines (`coverage-closure`, `references/seams-and-faults.md`).
