# Test Doubles and How to Keep Them Honest

Read this when you choose the kind of stand-in for a dependency, when a test uses a mock library on a type the application does not own, or when you consider Pact or recorded HTTP traffic. All sources were read on 2026-11-27.

## Taxonomy (Meszaros)

The names come from Gerard Meszaros, as summarised by Fowler (https://martinfowler.com/bliki/TestDouble.html, 2006-01-17; Meszaros: http://xunitpatterns.com/Mocks,%20Fakes,%20Stubs%20and%20Dummies.html):

| Kind | Fowler's definition | Use it for |
|---|---|---|
| Dummy | "passed around but never actually used" | filling a parameter list |
| Stub | "canned answers to calls made during the test" | one fixed answer, one fault |
| Spy | "stubs that also record some information based on how they were called" | recording calls when the specification states an interaction (same limit as a mock) |
| Mock | "pre-programmed with expectations which form a specification of the calls they are expected to receive" | an interaction that the specification itself states (a call count or an order, for example "retries exactly once"), and no other; only on a port you own |
| Fake | "actually have working implementations, but usually take some shortcut" | the core's tests, property-based tests, fuzzing, simulation |

Name the kind in tests; "mock" for everything hides whether a test checks state or interactions.

## Mock Only Types You Own

Freeman, Pryce, Mackinnon and Walnes, "Mock Roles, not Objects" (OOPSLA 2004, §4.1, https://jmock.org/oopsla2004.pdf): "Programmers should not write mocks for fixed types, such as those defined by the runtime or external libraries. Instead they should write thin wrappers to implement the application abstractions in terms of the underlying infrastructure." The Google Testing Blog restated it in 2020 as "Don't Mock Types You Don't Own" (https://testing.googleblog.com/2020/07/testing-on-toilet-dont-mock-types-you.html).

Rationale: a mock of a driver or SDK encodes your belief about that library. When the library behaves differently, the mock still passes. A wrapper you own has a small contract that a contract suite can check against the real library.
Limit: the wrapper itself still needs narrow integration tests against the real dependency; the rule moves the risk into one place, it does not remove it.

## Order of Preference

Software Engineering at Google, chapter 13 (https://abseil.io/resources/swe-book/html/ch13.html):

1. "A real implementation should be preferred over a test double."
2. "A fake is often the ideal solution if a real implementation can't be used in a test."
3. Stubs and mocks last: "Interaction testing should be avoided when possible."

The chapter gives the reasons: overused mocks "got out of sync with the real implementation", and interaction tests expose implementation details. A double is justified when the real implementation is slow or non-hermetic; the chapter names "a hermetic instance of a server, which has its life cycle controlled by the test" as the alternative. Today that is usually a container (Testcontainers, https://testcontainers.com/, libraries for Java, Go, .NET, Node.js, Python, Rust, Clojure, Scala and others).

The 2024 Testing Blog post keeps one use for mocks: "a code path that is hard to trigger (e.g., an error condition such as a timeout)" (https://testing.googleblog.com/2024/02/increase-test-fidelity-by-avoiding-mocks.html). Prefer a fault knob (`contract-tests.md`, step 4) on the verified fake, so the fault and the normal behaviour live in one checked implementation.

## Recording Wrapper Around the Real Dependency

A subclass or proxy of the real client that passes every call through and only counts calls, or releases a lock on cue. It never changes a result. Allowed when the real dependency cannot be made to fail on cue otherwise. It is rung 2 of the order in `../SKILL.md`, section Which Double, after the plain real dependency and before a verified fake and a mock, because every result still comes from the real dependency.
Limit: it is a double of a third-party type, so keep it minimal (no logic beyond counting and the cue) and test it against the real dependency. Example: `coverage-closure`, `references/seams-and-faults.md`, section Example: Counting Wrapper Around a Real Connection.

## Verified Fakes

A verified fake passes the same contract suite as the real adapter (`contract-tests.md`). The chapter adds that "The team that owns the real implementation should write and maintain a fake." Inside one code base, the owner of the adapter owns the fake and its suite. Turner-Trauring describes the same idea as "verified fakes" (secondary: https://pythonspeed.com/articles/verified-fakes).

A fake can also be the model in a stateful property-based test: Hypothesis "runs operations against both the real database and the in-memory representation of it" and reports a mismatch (https://hypothesis.readthedocs.io/en/latest/stateful.html). The same fake can then serve as an executable model (`formal-verification`, [`references/lightweight.md`](../../formal-verification/references/lightweight.md), section The Pattern From AWS ShardStore) and as the environment model for a model checker; checking such a model against the real system is [`references/infra/conformance.md`](../../formal-verification/references/infra/conformance.md) there.

## Consumer-Driven Contracts (Pact)

Pact records what each consumer actually uses of a provider's API and verifies the provider against it (https://docs.pact.io). The Pact docs list where it is not a good fit (https://docs.pact.io/getting_started/what_is_pact_good_for), among them:

- APIs "where the consumers cannot be individually identified (eg. public APIs)"
- APIs where the other team "will not also be using Pact", or where teams lack "good communication channels"
- situations where "you cannot control the data being used to generate the provider's responses"
- "Functional testing" of the provider, "Performance and load testing", and "pass through" APIs

For a third-party API, use a verified fake behind your own port instead. The Pact consumer docs ask you to exercise your real API client in the test, not a raw HTTP call (https://docs.pact.io/consumer).

## Record and Replay

WireMock records and replays HTTP traffic (https://wiremock.org/docs/record-playback); VCR.py does the same for Python and stores each recording in a file it calls a cassette (https://vcrpy.readthedocs.io/en/latest/usage.html). Their failure modes:

| Failure | Mechanism | Counter |
|---|---|---|
| stale recordings | the provider changes; the cassette does not. VCR.py's `all` mode exists "to ensure the responses are not out of date" | re-record on a schedule, or verify against the provider in a contract run |
| hidden extra calls | `new_episodes` "will always record new interactions", so an accidental new request becomes part of the cassette | replay with `none`, which "guarantees that no new HTTP requests will be made" |
| secrets in cassettes | the recording holds headers and bodies as sent | filter them before writing (VCR.py `filter_sensitive_data`, https://vcrpy.readthedocs.io/en/latest/advanced.html); real data needs the user's approval each time (`testing`, Test Data) |
| unsafe loading | VCR.py 8.2.1: "Load cassettes with a safe YAML loader, preventing arbitrary code execution when a cassette from an untrusted source is loaded (GHSA-rpj2-4hq8-938g)" (https://vcrpy.readthedocs.io/en/latest/changelog.html) | treat a cassette as code; never load one from an untrusted source |
| no faults | a recording holds only what happened while recording: no timeouts, no resets, no 503 | add faults on the fake or with Toxiproxy (`infra/http.md`) |

A cassette is a characterisation of the provider, not an oracle for your code: the expected result of your code still comes from a source on the list in `coverage-closure`, Two Notes on Every Test.
