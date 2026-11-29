# Supercov Offline Environment and Sandbox

Read this before you use `+supercov --sandbox`, or when a test command behind the offline wrapper cannot reach a proxy or the network. The online gate: `supercov-online.md`. The wrapper's contract is its docstring in the nix-darwin repository at `modules/_files/supercov/supercov.py`.

## The Offline Environment

Offline, the wrapper removes `TYPESAFE_API_KEY`, `TYPESAFE_BASE_URL`, `TYPESAFE_DEFAULT_MODEL` and `OPENROUTER_API_KEY` from the environment and sets `TYPESAFE_BASE_URL` to `http://127.0.0.1:9`, a closed local port, so a Jev command that slips through fails to connect. Then it replaces itself with the binary, so signals reach the binary as usual. The dry run of `online` gets the same URL and the placeholder key `dry-run`.

**Proxies.** Supercov's HTTP client sends even the loopback URL of the offline and dry-run environment to a proxy named in `HTTP_PROXY`, `HTTPS_PROXY` or `ALL_PROXY`, in upper or lower case (measured 2026-11-28 with a listener standing in for the proxy). So both environments set `NO_PROXY` and `no_proxy` to the same list: the entries of both variables, trimmed, without duplicates, plus `127.0.0.1`. Only that exact entry helped; `localhost`, `127.0.0.0/8` and `127.0.0.1:9` did not, and `NO_PROXY` wins over `no_proxy`. The proxy variables stay set, because the measured test command inherits them and may need them for its own downloads. Limit: a test command that must reach `127.0.0.1` through a proxy loses that route.

## Strict Offline: `--sandbox`

`+supercov --sandbox -- <cmd>` runs the binary under `/usr/bin/sandbox-exec`: `(allow default)`, `(deny network*)`, then loopback and Unix sockets allowed again for a local database. macOS only; elsewhere exit 78. Apple marks `sandbox-exec` as deprecated.

What it stops and what not, run 2026-11-28 with the profile from `supercov.py` and a Python probe inside it: a direct TCP connection to 1.1.1.1:443 failed (`[Errno 1] Operation not permitted`); `getaddrinfo("example.com")` resolved; a `CONNECT example.com:443` sent to a listener on 127.0.0.1 outside the sandbox arrived. So it stops direct connections to other hosts. It does not stop DNS lookups or traffic relayed by a proxy, SOCKS port or daemon that listens on loopback or a Unix socket (a Docker daemon, for example). It guards against the binary's own uploads; it is no jail.

**Gradle does not start under `--sandbox`.** Run 2026-11-28, Gradle 9.8.2, JDK 25.0.3: `+supercov --sandbox -- ./gradlew --offline --no-build-cache :engine:test` exited 1 with `java.net.SocketException: Operation not permitted`; the same command without `--sandbox` exited 0. Use the plain offline wrapper for JVM builds. Vitest 5.0.5 ran with the plain offline wrapper (`supercov.md`). Not measured under `--sandbox`: Vitest, Jest, Rust, Testcontainers.

Prefer `--sandbox` when the tests run code you do not trust or the task forbids network access, and the runner is one that ran under a network-denying profile (`supercov.md`, "Measured Run").
