# JavaScript and TypeScript

Read this for JS/TS idioms and tools behind the general rules. Versions checked on npm on 2026-11-27.

- **Ports:** a TypeScript interface (or a plain object of functions) passed to a factory, `createReservations({ store, clock })`. Module mocking (`vi.mock`, `jest.mock`) replaces a module for the whole test file; it is a link seam (`../legacy-seams.md`), so prefer passing the port.
- **HTTP:** MSW 3.0.8 intercepts at the network level: "In the browser, MSW leverages the standard Service Worker API", and in Node it "intercepts raw socket connections at the lowest possible level" (https://mswjs.io/). The client code runs unchanged. Take status codes and bodies for the handlers from the provider's contract.
- **File system:** Vitest 5.1.2 recommends memfs (4.80.1): "Instead, we recommend using memfs to do that for you" (https://vitest.dev/guide/mocking/file-system). memfs models no crash or fsync behaviour (`../infra/filesystem.md`).
- **Timers:** `vi.useFakeTimers()` replaces `setTimeout` and `setInterval`; "By default, fake timers only move when you advance them" with `vi.advanceTimersByTime`, `vi.advanceTimersToNextTimer` or `vi.runAllTimers` (https://vitest.dev/guide/mocking/timers). This is global for the test file. For the clock as a port, pass a `now(): number` function instead.
- **Effect 4.1.7:** services as Layers; `TestClock` from `effect/testing` "only moves forward when we adjust it manually using the `TestClock.adjust` and `TestClock.setTime` functions" (https://effect.website/docs/v4/testing/testclock). The v3 docs warned against leaking a service's own dependencies into its interface, because that "complicates testing" (https://effect.website/docs/v3/requirements-management/layers).
- **Real systems:** testcontainers 12.2.2 for Node.
- **Contract suite:** a function `describeReservationStore(name, makeStore)` that calls `describe` and the `it` blocks; call it once per implementation.
- **Async interleavings:** fast-check 4.11.0's scheduler (`coverage-closure`, `references/seams-and-faults.md`).
