# Coverage Gates in CI

Read this when you add, change or argue about a coverage check that can fail a build or a pull request.

## Gate on the Change, Not on the Whole

A global floor ("the project stays above 80 %") invites chasing the number. The easiest way to raise a global percentage is a test that runs many lines and checks little, or an exclusion without a reason. Origin: the design of this skill set, approved by the user on 2026-11-27, after Goodhart's law (a measure that becomes a target stops measuring). Limit: a global floor still catches a large drop, so keep one if it exists, but do not raise it to force work.

Prefer a **patch gate**: of the executable lines this change added or modified, how many ran? It asks something the author of the change can answer, and it does not punish a change for old gaps.

| Tool | Command | Source |
|---|---|---|
| Supercov | `+supercov runs patch --base origin/main --min-lines 100` | `+supercov docs cli`, v4.28.0 |
| diff-cover (any tool that writes Cobertura, Clover or JaCoCo XML, or LCov) | `diff-cover coverage.xml --fail-under=80` | <https://pypi.org/project/diff-cover/>, version 11.0.5, read 2026-11-27 |

Supercov's `patch` compares against the merge base of `--base`, so commits that others landed after you branched do not count against you. A shallow clone has no merge base; check out with full history. A change with no executable lines passes as "No executable changes".

## Fail Only When the Run Can Answer

A gate over a failed suite turns a red build green. Supercov's `runs check` and `runs patch` exit 2, not 0 or 1, when the test command failed, when the run no longer matches the checkout, or when a metric has nothing eligible or was not measured (`+supercov docs cli`). Treat exit 2 as a failed build.

For other tools, make the gate step depend on the test step's success and on a non-zero count of tests run (SKILL.md, Honesty Rules 3 and 4).

## What to Fail On

| Fail when | Why |
|---|---|
| the test command failed, or ran 0 tests | the coverage figure means nothing then |
| a changed line in pure core code is not covered at the layer's criterion | core decisions are where MC/DC pays (SKILL.md, Targets by Layer) |
| a new exclusion or defensive marker has no reason | an exclusion without a reason is a bug (`exclusions.md`) |
| the measured scope changed without a change to the scope configuration | a silently smaller denominator raises every percentage |

Do not fail on: a coverage loss that `diff` attributes to a flaky or timing-dependent end-to-end run (rerun first; Supercov says so in its `diff` output), or on glue code that the layer table excludes.

## Ratchets

A ratchet stores the current figure and fails if a change lowers it. It stops decline without demanding a jump. Rules:

- Ratchet per criterion and per tool, never a single blended number.
- Store the figure in the repository, so that raising it is a reviewed change.
- Allow an explicit, reasoned decrease (for example, when a module moves out of scope). Without that escape the ratchet teaches people to add exclusions instead.

## Floors per File or Layer

`+supercov runs check --min-branches 90 --per-file` applies the floor to every file. Use it for a core directory, not for the whole project: `--test-file`, `--kind` and the scope variables narrow it (`+supercov docs cli`). With other tools, run the core package as its own report.

## The Supercov GitHub Action

The vendor ships a GitHub Action (`supercorp-ai/supercov@v4`, inputs `command`, `min-changed-lines`, `min-lines`, `min-branches`, `min-mcdc`), documented in `+supercov docs cli`. It runs the tests, comments on the pull request with the changed lines no test ran, and needs no account. This skill does not cover setting it up. Before you add it, check two things: the tag `@v4` moves with every release, which bypasses a supply-chain cooldown (pin a commit SHA instead), and the vendor says that apart from the comment "everything else stays on the runner". Not checked: what the action sends, and whether it ever calls Jev.

## Report Format in a Pull Request

Quote the run ids and the `diff` output, and name tool and criterion:

```text
Supercov 4.28.0, run_590673600daa2534 -> run_e173dd9972723fff
lines +8.34pp, branches +25pp, MC/DC +50pp
gained: 1 line, 3 branches, 3 MC/DC conditions
```

This output is from a measured run on a small Python fixture, 2026-11-27.
