# Threads and Environment Values Inside One Process

Read this when the code under test uses threads, executors, semaphores or locks inside one process, or reads the CPU count, a system property, an environment variable or injected configuration (Spring `@Value`). Neither leaves the process, so neither gets a port (`../SKILL.md`, section Decide First), but both need control in a test. Java examples; the rules carry over to other languages.

What other skills already own, and this file does not repeat:

- Wait for a condition with a timeout, never a fixed `sleep`; force the overlap with a barrier or a latch: `testing`, section Deterministic Tests.
- A latch at the seam for one interleaving, Fray and Lincheck for exploring many, and when to write a model instead: `coverage-closure`, `references/seams-and-faults.md`.

## Prove the Threads Are Queued Before You Release Them

Rule: a test of blocking, ordering or fairness first shows that the competing threads are waiting, with a bounded poll, and only then releases a permit or a lock.

- How: poll `Semaphore.getQueueLength()` or `hasQueuedThreads()` (the same exist on `ReentrantLock`), or `Thread.getState()` until it is `WAITING` or `TIMED_WAITING`, against a deadline. The `Semaphore` Javadoc calls these estimates "designed for use in monitoring system state, not for synchronization control" (https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html). That is enough for a test that only waits until the count is reached; do not build production logic on it.
- Rationale: without the check, the test races its own threads. A thread that has not reached `acquire()` yet makes any order look right or wrong by chance.
- Limit: queued threads alone do not show fairness. See the next section.

## A Fairness Test Needs a Newcomer

Rule: to check that a primitive is fair (first come, first served), let a new thread ask for the permit while others are queued, and assert that it does not get it. Use `tryAcquire(0, TimeUnit.SECONDS)` for the newcomer, not `tryAcquire()`.

- Origin: the `Semaphore` Javadoc. A non-fair semaphore permits barging: "a thread invoking acquire() can be allocated a permit ahead of a thread that has been waiting". And: "Even when this semaphore has been set to use a fair ordering policy, a call to `tryAcquire()` *will* immediately acquire a permit if one is available"; "If you want to honor the fairness setting, then use `tryAcquire(0, TimeUnit.SECONDS)`".
- Measured on 2026-11-28 with JDK 25.0.3 (`java Fair.java`, 1000 rounds per mode). Three threads queued one after the other (proved with the bounded poll above), then released one permit at a time: FIFO order in 1000 of 1000 rounds with `new Semaphore(0, true)` and also in 1000 of 1000 with `new Semaphore(0, false)`. That test cannot tell the two apart. One thread queued, then `release()` and at once `tryAcquire(0, TimeUnit.SECONDS)` from the test thread: the newcomer got the permit in 0 of 1000 rounds when fair, and in 973 of 1000 when not fair.
- Rationale: in both modes `release()` wakes the head of the queue, so a test with only queued threads passes with the non-fair mutant.
- Limit: the newcomer test is a race. It catches the non-fair mutant most of the time, not every time; repeat it (the measurement above missed in 27 of 1000 rounds) or control the schedule with Fray (`coverage-closure`, `references/seams-and-faults.md`).

## Put a Timeout on Every Test That Can Block

Rule: annotate every test that waits on a lock, a semaphore, a latch or a queue with JUnit's `@Timeout`, so that a deadlock fails the test instead of hanging the build. Where the code blocks without reacting to an interrupt (`acquireUninterruptibly()`, `synchronized`), use `threadMode = Timeout.ThreadMode.SEPARATE_THREAD`.

- Origin: JUnit 6.1.3 user guide, Timeouts (https://docs.junit.org/current/writing-tests/timeouts.html): with `SAME_THREAD`, the default, "the main thread is interrupted from another thread"; with `SEPARATE_THREAD` "the execution of the annotated method proceeds in a separate thread".
- Measured on 2026-11-28 with JUnit 6.1.3 and JDK 25.0.3, a test that calls `new Semaphore(0).acquireUninterruptibly()` under `@Timeout(1)`: with `SEPARATE_THREAD` it failed after 1 second with `TimeoutException: ... timed out after 1 second`; with `SAME_THREAD` it was still running when `gtimeout 15` killed the JVM (exit 124).
- Rationale: an interrupt is only a request. Code that ignores it keeps the main thread blocked, so the same-thread timeout never fires.
- Limit: `SEPARATE_THREAD` runs the method on another thread, so code that depends on thread-local state can behave differently; the guide keeps `SAME_THREAD` as the fallback default for thread-sensitive frameworks such as Spring.

## Environment Values Are Inputs

Rule: the CPU count, system properties, environment variables and injected configuration (Spring `@Value`) are inputs like the clock. Read each one once at the edge, pass the value to the constructor, and keep the production default there, for example `Runtime.getRuntime().availableProcessors()`. Add one wiring test that checks that the default reaches the constructor.

- Rationale: code that reads `System.getProperty` or `availableProcessors()` deep inside cannot be driven to a branch that needs one CPU or a missing property, because a test cannot change the machine and should not change global state that parallel tests share.
- Limit: the wiring test is the only check of the default; the other tests pass the value directly. For a DI container the wiring test also checks which constructor the container picks (`lang/java.md`, Ports).
