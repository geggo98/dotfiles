# P, Quint and FizzBee: Design Languages Besides TLA+

Read this when a team finds TLA+ syntax a barrier, or wants model-based testing from the same specification.

All three check designs, not code. The ledger rules and the small-scope warning of SKILL.md apply unchanged. Claims about ease of use come from the projects themselves.

## Maturity, Checked 2026-11-27

| | P | Quint | FizzBee |
|---|---|---|---|
| Maintainer | AWS (p-org) | Quint (quint-co, formerly Informal Systems) | small team, about 12 contributors on GitHub |
| Latest | P 3.1.0 (NuGet, 2026-06-03; tag `p-3.1.0`) | v0.35.0 (2026-11-27); nixpkgs has 0.33.1 | v0.5.4 (2026-10-01), last commit 2026-11-20 |
| Model | communicating state machines, spec monitors | TLA semantics with programming syntax | Starlark (Python-like) |
| Checker | P checker (systematic testing of interleavings) | `quint run` (random simulation), `quint verify` (Apalache by default, TLC as option) | built-in model checker |
| Link to code | PObserve: checks service logs against P monitors | Quint Connect: Rust only (crate `quint-connect` 0.1.2, 2026-05-25); traces in ITF (Informal Trace Format, JSON) for other languages | model-based testing with Go adapters |
| Source | https://github.com/p-org/P | https://github.com/quint-co/quint | https://github.com/fizzbee-io/fizzbee |

**P** is the safest choice of the three for long-term use: maintained by AWS. Its docs say: "Only specifying safety properties is not enough" and "Always specify both safety and liveness specifications" (https://p-org.github.io/P/advanced/importanceliveness/). Liveness uses `hot` states in spec monitors, observer machines that watch events and flag a run that stays in a `hot` state forever (https://p-org.github.io/P/manual/monitors/). PObserve is described at https://p-org.github.io/P/advanced/pobserve/pobserve/.

**Quint** gives TLA+ semantics with familiar syntax and reuses Apalache and TLC. For model-based testing outside Rust, parse the ITF traces yourself.

**FizzBee** has the lowest entry barrier and ships pattern specs, but is young and small. Check its activity before you build a long-lived model on it.

## Quint Example (Run)

```quint
module tickets {
  const BUYERS: Set[str]
  var phase: str -> str
  var sold: Set[str]

  action init = all {
    phase' = BUYERS.mapBy(_ => "new"),
    sold' = Set(),
  }
  action read(p) = all {
    phase.get(p) == "new",
    sold == Set(),
    phase' = phase.set(p, "seen"),
    sold' = sold,
  }
  action confirm(p) = all {
    phase.get(p) == "seen",
    phase' = phase.set(p, "confirmed"),
    sold' = sold.union(Set(p)),
  }
  action step = nondet p = oneOf(BUYERS) any { read(p), confirm(p) }
  val noOversell = sold.size() <= 1
}

module main {
  import tickets(BUYERS = Set("a", "b")).*
}
```

Run on 2026-11-27 with nixpkgs Quint 0.33.1:

```zsh
nix shell nixpkgs#quint -c \
  quint run --main=main --invariant=noOversell --max-steps=5 --max-samples=1000 --seed=1 tickets.qnt
```

```text
[State 4]
{ main::tickets::phase: Map("a" -> "confirmed", "b" -> "confirmed"),
  main::tickets::sold: Set("a", "b") }
[violation] Found an issue (15ms at 200 traces/second).
error: Invariant violated                                            # exit 1
```

`quint run` samples random traces. No violation after N samples is evidence, not a proof; use `quint verify` for an exhaustive bounded check. `--out-itf out_{seq}.itf.json` writes the traces in ITF JSON for a test harness. Not run here: `quint verify`, which needs an Apalache server or downloads the version named by `--apalache-version` (`quint verify --help`, 0.33.1).

P and FizzBee: not run. Neither is in nixpkgs (checked 2026-11-27).

## Limits

- Same as TLA+: the model is checked, not the code. Model-based testing or log checking closes the gap only for the paths it exercises.
- Version and maintainer facts above change fast; re-check them before you recommend a tool for a long-lived model.
