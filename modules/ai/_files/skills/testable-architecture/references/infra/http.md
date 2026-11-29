# HTTP and Web Services: What a Fake Must Model

Read this when you write or review a fake for a remote service, or test retry, timeout or idempotency code around an HTTP client. Sources read on 2026-11-27.

## Model These

- **Timeouts, separately for connect and for the response.** They need different handling: after a connect timeout the request did not arrive; after a response timeout it may have.
- **Partial failure.** Amazon's Builders' Library: "A timeout or failure doesn't necessarily mean that side effects haven't happened." "If doing the side effects multiple times is undesirable, a best practice is designing APIs to be idempotent, meaning they can be safely retried" (https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter; the old aws.amazon.com/builders-library URL redirects there). The fake must be able to apply a change and then fail the reply.
- **Retry only idempotent calls**, with capped exponential backoff and jitter (same article). The test checks that a non-idempotent call is not retried after a response timeout, unless it carries an idempotency key the API contract defines.
- **Error responses** the API contract lists: 4xx with their bodies, 429 with `Retry-After`, 5xx, and malformed or truncated bodies.
- **Slow bodies and resets** mid-stream.

Take the status codes and bodies from the provider's contract (OpenAPI document, interface documentation), not from a recording; that contract is also the oracle for the client's behaviour.

## Fault Knobs

| Knob | Exercises | Where |
|---|---|---|
| connect timeout, response timeout | timeout handling, retry decision | fake, or a library stub (`../lang/*.md`) |
| apply the change, then fail the reply | "did it happen?" logic, idempotency key | fake |
| 429, 503 on call N | back-off, circuit breaker | fake |
| latency, bandwidth limit, reset, slow close | real socket behaviour | Toxiproxy |

Toxiproxy is a TCP proxy for these faults (https://github.com/Shopify/toxiproxy, release 2.13.0 of 2026-10-14, checked on GitHub). Its README lists the toxics `latency`, `down`, `bandwidth`, `slow_close`, `timeout`, `reset_peer`, `slicer`, `limit_data` and `packet_loss`. Testcontainers ships a module for it (`org.testcontainers:testcontainers-toxiproxy:2.0.5` for Java, https://java.testcontainers.org/modules/toxiproxy/).

## When the Real Service Wins

The real provider (or its sandbox) runs in the contract suite's real run, on a schedule, because it changes without notice. For a provider your own organisation runs and whose consumers are known, consumer-driven contracts are an option (Pact, `../test-doubles.md`). Recordings are a last resort; see their failure modes in `../test-doubles.md`.
