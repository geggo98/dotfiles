# Clock and Timers: What a Fake Must Model

Read this when code reads the current time, measures a duration, sleeps, schedules a timer or computes a local date. Sources read on 2026-11-27.

## Inject the Clock

The Java API states the reason: "Applications use an object to obtain the current time rather than a static method. This can simplify testing" (`java.time.InstantSource`, since Java 17, https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/InstantSource.html). The same holds in every language: the core takes a clock, or takes the current instant as a value from the shell. The `testing` skill already forbids reading the system time in code under test.

## Model These

- **Wall time and monotonic time are different ports.** Go: "the wall clock is for telling time and the monotonic clock is for measuring time" (https://pkg.go.dev/time). Python's `time.monotonic` "cannot go backwards" and "is not affected by system clock updates" (https://docs.python.org/3/library/time.html#time.monotonic). Code that measures a timeout with wall time breaks when the wall clock is set back; the fake must be able to show that.
- **Backward and forward jumps of the wall clock** (NTP correction, manual change, a VM resumed after suspension). The fake moves wall time independently of monotonic time.
- **Time zones and daylight saving.** A local time can occur twice (clocks go back) or not at all (clocks go forward). Pass the zone as a value; test both transitions of the zone the requirement names, plus 29 February and the end of a month (`testing`, Test Data).
- **Timer order.** Two timers due at the same instant, a timer set while another fires, a timer cancelled just before its deadline. The fake fires timers in a defined order and documents it, so a test can rely on it.
- **Cost of work.** Under virtual time, computation takes zero time. Cats Effect: "everything except for `sleep` is instantaneous and does not cause time to advance" (https://typelevel.org/cats-effect/docs/core/test-runtime). A deadline that slow work would miss never fires in such a test; let the fake advance time inside a slow step where the requirement depends on it.

## Fault Knobs

| Knob | Exercises |
|---|---|
| set wall time back by one hour during an operation | duration and expiry logic |
| advance monotonic time past a timeout without wall-time change | timeout path |
| move to the instant before a daylight-saving gap or overlap | local-time arithmetic |
| two timers at one instant | ordering assumptions |
| pause the clock; advance by hand | every TTL and back-off schedule |

## Virtual-Time Runtimes

Some runtimes provide the fake clock for you. Each has limits on what it controls; the language files give the details.

| Runtime | Control | Limit |
|---|---|---|
| kotlinx-coroutines-test `runTest` | skips `delay` | delays on dispatchers without the test scheduler are real (`../lang/kotlin.md`) |
| Cats Effect `TestControl`, ZIO `TestClock`, Effect `TestClock` | virtual time for the effect runtime | only code that takes time from the runtime (`../lang/scala.md`, `../lang/javascript-typescript.md`) |
| Tokio `time::pause` | auto-advance when idle | `current_thread` runtime only (`../lang/rust.md`) |
| Go `testing/synctest` | fake clock inside a bubble (the goroutines `synctest.Test` starts) | only goroutines in the bubble (`../lang/go.md`) |
| Python time-machine | patches the time functions | not time read by C libraries (`../lang/python.md`) |

Global patching (freezegun, `with-redefs`, monkeypatching `time.time`) leaks across threads and parallel tests. Prefer an injected clock; use patching only for code you cannot change yet (`../legacy-seams.md`).
