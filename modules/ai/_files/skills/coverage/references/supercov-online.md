# Supercov Online

Read this before any `+supercov online` call, or when the wrapper exits 64, 75, 77 or 78. Offline commands and measured offline runs: `supercov.md`. Proxies and `--sandbox`: `supercov-sandbox.md`. Measured Jev runs and their cost: `supercov-jev-runs.md`. What an online call sent: `supercov-usage.md`. Signals and 128+N: `supercov-signals.md`. `online.log` and refused state files: `supercov-state.md`. The wrapper's contract is its docstring in the nix-darwin repository at `modules/_files/supercov/supercov.py`. The exits, messages and log lines below were checked against that file on 2026-11-28 with a fake binary in place of Supercov.

## Exit Codes

| Exit | Meaning | What to do |
|---|---|---|
| 64 | wrong usage, a Jev command offline, or `online` arguments that are no Jev command | read stderr: it names the reason |
| 75 | an `ask` dry run finished with status 0; nothing was sent | show the dry run, ask the user, repeat with `online --approved` |
| 77 | online use refused: host option off, or `SUPERCOV_JEV` not `ask` or `always` | stay offline |
| 78 | something to configure is missing: no key, `--sandbox` without `/usr/bin/sandbox-exec`, or the Supercov binary fails to start on an online call | stay offline; ask the user nothing about a key |
| 128+N | signal N ended the binary (130 Ctrl-C, 143 SIGTERM, 129 SIGHUP, 131 SIGQUIT), or a signal stopped the start before the binary existed | report it (`supercov-signals.md`) |
| other | Supercov's own exit code: also that of a failing dry run, and that of a binary that handled a forwarded signal (the log line then ends in `sig=`) | read Supercov's output |

So 77 always means "refused". Origin: until 2026-11-28 a finished dry run also exited 77, and an agent had to read stderr to tell "ask the user" from "refused". `+supercov usage` has its own codes (`supercov-usage.md`).

## The Online Gate

Three commands send source code to Jev, a hosted model, in five forms: `quality`, `quality patch`, `security`, `security patch` and `runs <id> assertions assess`. Offline, the wrapper ends them with exit 64 and does not start the binary:

```text
+supercov: refused offline: `security` sends source code to Jev. Online use: `+supercov online ...` (see the coverage skill)
```

`runs latest assertions assess` gives "`assertions assess` sends source code to Jev" with the same hint. The hint appears only where `online` would take the same arguments. `runs latest assess` is refused online too, so its message gives the reason but no online hint.

**Readers of saved assessments run offline.** As the first word after `quality` or `security`, these read a saved snapshot and need no key: `gaps`, `file`, `scope`, `snapshots`, `show`, `diff`, and for `quality` also `clean`. So `+supercov security gaps` runs offline. A reader in another position exits 64: `security --json gaps` is refused, `security gaps --json` runs. Origin: run 2026-11-28 on Supercov 4.28.0 without a key and under `sandbox-exec` with `(deny network*)`: each `security` reader exited 0; the list is the one `security --help` prints, and `quality clean` is in `quality --help`.

**`security clean` exits 64, offline and online.** Supercov 4.28.0 knows it, but `security --help` does not list it. In a scratch copy it printed "Removed 22 saved security assessment(s)" and needed no key. Rationale: the wrapper runs only what the help lists (fail closed), and online it would be logged as a send although nothing goes to Jev. Offline it says, without the online hint:

```text
+supercov: refused offline: `security clean` is missing from `security --help`; it removes saved assessments
```

`+supercov online [--approved] <args>` accepts only these five forms:

- `quality` or `security` with options or a path;
- `quality patch` or `security patch`, with `patch` as the first word after the command (elsewhere, the call counts as `quality` or `security`);
- `runs <id> assertions assess`, with `<id>` `latest` or `run_<hex>` and `assertions assess` right after the id.

`--approved` goes first; anywhere else it exits 64. Every other argument list exits 64 before the host option, `SUPERCOV_JEV` and the key are checked, starts no binary and writes no log line. Each such refusal ends with the same sentence:

```text
+supercov: refused online: `quality gaps` reads a saved assessment and needs no key or network; run it offline: +supercov quality gaps (same arguments). Online runs only `quality`, `security` (each with `patch`) and `runs <id> assertions assess`; other commands go through the offline form, if it allows them
```

The other reasons before that sentence:

- `` `quality clean` removes saved assessments and needs no key or network; run it offline: +supercov quality clean (same arguments) ``
- `` `security clean` removes saved assessments and calls no Jev; `security --help` does not list it, so the wrapper does not run it ``
- `` a `--` would start a test command with the key; run it offline ``
- `a help flag needs no key; run it offline`
- `` `<word>` is no Jev command ``, for example `` `runs` is no Jev command `` for `runs latest files`

After the shape check, the call runs only if all of these hold:

| Condition | Otherwise |
|---|---|
| `my.ai.supercov.online = true` on this host | exit 77, "online use is off on this host" |
| `SUPERCOV_JEV` is `ask` or `always` | exit 77 |
| a key exists (the wrapper finds it; never look for it yourself) | exit 78, stays offline; do not ask the user anything |

Origin: user request of 2026-11-27 (online use only after approval and only with a key). Rationale: a missing key is the owner's setup decision, and asking pushes towards sending code; reading the key file would put a secret into the transcript.

**The dry run.** With `SUPERCOV_JEV=ask`, every call without `--approved` runs only a dry run: Supercov's `--dry-run`, the placeholder key `dry-run` and the provider URL `http://127.0.0.1:9`, where nothing listens. A dry run that finished with status 0 exits 75, with "dry run only. Ask the user, then repeat with `online --approved`" on stderr. Show the user what Supercov printed (requests, files, estimated tokens and cost); after a yes, repeat with `online --approved`. A dry run that fails exits with its own status, and stderr shows the same line (not after a forwarded signal), so go by the exit code: only 75 means "ask".

**`SUPERCOV_JEV=always`** sends every call at once: no dry run, no `--approved` needed. Measured 2026-11-28 with a fake binary: `online quality x` and `online --approved quality x` both ran without `--dry-run`; both usage rows have `approved` 1, while the log's `approved=` is the `--approved` flag (0, then 1).

**The approval note.** Set `SUPERCOV_APPROVAL_NOTE` on the `online --approved` call itself to the user's approval, quoted in a few words, with no secret, key or name of a third party in it; the wrapper cannot check the note, and the usage record stores it with that call. Afterwards show the user `+supercov usage --last` (`supercov-usage.md`, "What the Agent Does").

**The online log.** `$XDG_STATE_HOME/supercov/online.log` gets a `status=started` line before the binary starts and a closing line with the call's exit status after it, `dry-run` for a dry run that finished with status 0, and `sig=INT` when a signal was forwarded. It holds fixed command names, never the key, source code or repository name. Fields, examples and refused state files: `supercov-state.md`. A log or record that cannot be written costs a stderr line and never changes the exit status, also with a broken stderr.

**Probe whether online is possible** the first time Supercov is about to be used in the session, before the Jev question (SKILL.md, section "How to Measure"). On the answer `never`, make no `+supercov online` call.

```zsh
+supercov online --check
```

| Exit | Output | Meaning |
|---|---|---|
| 0 | `online possible (key: sops)` or `online possible (key: env)` | ask the Jev question (once per session, the first time Supercov is about to be used) |
| 64 | usage message | `--check` was followed by another argument |
| 77 | "online use is off on this host" on stderr | stay offline, ask nothing |
| 78 | "no key: …" on stderr | stay offline, ask nothing |

`--check` needs no `SUPERCOV_JEV`, starts no binary and writes no log. The wrapper's unit tests cover these exits: `modules/_files/supercov/test_supercov.py`, run with `python3 -I test_supercov.py` in that directory (300 tests, about 2 minutes, on 2026-11-29). Do not read or test the key's location yourself.

**Where the source goes.** With the sops key, the wrapper sets the provider URL to OpenRouter (`https://openrouter.ai/api`) and the model to `typesafe/jev-1.13`. With `TYPESAFE_API_KEY` already in the environment (`key: env`), it keeps the caller's `TYPESAFE_BASE_URL` and model, so the source goes wherever those point.
