# Cache: What a Fake Must Model

Read this when you write or review a fake cache, or test cache-aside, read-through or write-through code. Sources read on 2026-11-27.

## Model These

- **Eviction at any time.** Redis evicts "keys according to the chosen eviction policy" whenever memory exceeds `maxmemory`; under `noeviction`, "the server will return an error when you try to execute commands that cache new data" (https://redis.io/docs/latest/develop/reference/eviction/). The fake must be able to drop any key between two calls, and to fail a write.
- **TTL on the injected clock.** Expiry follows the same clock port as the rest of the core (`clock.md`). A fake that reads the system time cannot test "expires after 300 s" without waiting.
- **The stale-set race.** Facebook's memcache paper: "A stale set occurs when a web server sets a value in memcache that does not reflect the latest value that should be cached. This can occur when concurrent updates to memcache get reordered." The same section names thundering herds, and both are solved there with leases ("Scaling Memcache at Facebook", NSDI 2013, https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170.pdf).
- **Cache unavailable.** Timeouts and connection errors on get and set. The core must fall back to the source of truth or fail as the requirement says.
- **Old formats.** During a rolling deploy the cache holds values written by the previous version (`testing`, Test Data, corrupt data).

## Fault Knobs on the Fake

| Knob | Exercises |
|---|---|
| evict key K before the next get | miss path, recomputation |
| reject writes (out of memory) | set failure handling |
| advance the clock past the TTL | expiry |
| time out get or set | fallback to the source |
| pause between "miss", "read source" and "set" | the stale-set race |

For the stale-set race, the fake exposes a hook between the three steps. Two tasks run: A misses and reads the old value; B writes the new value and invalidates; A sets the old value. Force that order with a barrier (`coverage-closure`, `references/seams-and-faults.md`, Force an Interleaving), then check the requirement, for example "a read after a completed write never returns the old value for longer than the TTL".

## Differential Check

Run the core's suite once with the cache and once with a cache that always misses, and expect the same answers. This follows SQLite's practice of running its suite with optimisations on and off (https://www.sqlite.org/testing.html, page dated 2026-04-21). A difference is a bug in the cache logic or a dependency on cached state. Limit: this holds only where the design allows no stale reads. Where it allows stale reads within the TTL, compare only the answers read after the TTL has passed on the injected clock (`clock.md`).

## When the Real Cache Wins

Use the cache server in a container for the adapter's serialisation, TTL units and eviction policy configuration. For a proof that no interleaving serves stale data past a bound, write a model with nondeterministic `Evict` (`formal-verification`, [`references/infra/cache.md`](../../../formal-verification/references/infra/cache.md), sections Actions the Model Must Allow and The Stale-Set Race).
