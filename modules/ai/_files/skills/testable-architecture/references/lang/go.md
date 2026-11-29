# Go

Read this for Go idioms and tools behind the general rules. Versions checked on go.dev and the Go module proxy on 2026-11-27; current Go releases are 1.27.4 and 1.26.11.

- **Ports:** small interfaces declared by the consumer, next to the code that uses them, with only the methods it calls. The real adapter satisfies them implicitly. For the clock, a `func() time.Time` field is often enough.
- **HTTP:** `net/http/httptest`: "NewServer starts and returns a new Server listening on a local network loopback interface" (https://pkg.go.dev/net/http/httptest). The handler can stall, return 503 or close the connection; the client code runs unchanged.
- **File system:** afero v1.15.0 `MemMapFs`, "a fully concurrent-safe, read/write in-memory filesystem" (https://github.com/spf13/afero), if the code takes an `afero.Fs`. For code that only reads, accept an `fs.FS` and pass `fstest.MapFS`, "a simple in-memory file system for use in tests" (https://pkg.go.dev/testing/fstest). Neither models crashes or fsync (`../infra/filesystem.md`).
- **Virtual time:** `testing/synctest`. Go 1.25 made it generally available: `synctest.Test` runs a function in a "bubble" where "time package functions operate on a fake clock and the clock moves forward instantaneously if all goroutines in the bubble are blocked"; the Go 1.24 experiment API "will be removed in Go 1.26" (https://go.dev/doc/go1.25). Inside the bubble "The initial time is midnight UTC 2000-01-01", and the docs advise "Avoid using the network. Use a fake network implementation as needed" (https://pkg.go.dev/testing/synctest). It does not explore interleavings.
- **Real systems:** testcontainers-go v0.45.0 (GitHub release of 2026-11-05).
- **Contract suite:** `func testReservationStore(t *testing.T, newStore func(t *testing.T) ReservationStore)` with `t.Run` per case; call it from `TestSQLStore` and `TestFakeStore`.
- **Race detector:** run the contract suite with `-race`; a fake guarded by a mutex must stay race-free under the same calls as the real adapter.
