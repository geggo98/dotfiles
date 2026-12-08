# Skill evals: measurement scripts

These scripts run the evals of the own skills (`modules/ai/_files/skills/<skill>/evals/evals.json`)
and check the evals before they enter the repository. The eval format, the rules for an eval and
the results of the measurements are in `docs/ai-tooling.md`, section "Skill evals".

## Scripts

All scripts are Python 3 with the standard library only, as `scripts/push-guard.py`; call them
with `python3 -B -I`. The exception is `run.workflow.js`, a script for the Workflow tool of Claude
Code: an agent in a Claude Code session calls that tool, and the tool starts the agents that the
script names. Without arguments, each script except `test_skill_evals.py` prints its usage and exits 2; `prep.py --help` prints the full help.

| Script | Call | Exit codes |
|---|---|---|
| `prep.py` | `--skills DIR --out DIR [--runs N] [--only a,b] [--eval skill:id ...] [--include-harness-built]` | 0 ok; 2 wrong usage or an eval that cannot be staged |
| `run.workflow.js` | Workflow tool, `args` from `prep.py` | none; an item that did not finish comes back with `"failed": true` |
| `aggregate.py` | `RESULT.json [--tsv FILE] [--json FILE]` | 0 ok; 1 failed items in the input; 2 unreadable input, wrong usage or no finished item |
| `audit.py` | `TRANSCRIPT_DIR WORKSPACE_ROOT` | 0 no hard violation; 1 hard violation; 2 0 agent files or wrong usage |
| `validate.py` | `SKILLS_DIR` | 0 clean; 1 problems; 2 no `evals.json` or wrong usage |
| `shape-scan.py` | `SKILLS_DIR [--drafts] [--words a,b]` | 0 no findings; 1 findings; 2 0 lines scanned or wrong usage |
| `shape-scan.py` | `--selftest` | 0 every pattern works; 1 a pattern fails |

- `prep.py` deletes and rebuilds `--out`. It stages all evals, or only the skills of `--only` and the single evals of `--eval`. For each eval and run it writes a directory `<skill>-<id>-r<k>/`. It holds `TASK.md` (the prompt only), `EVAL.json` (the expectations, for the grader) and a `work` directory with exactly the files the eval declares, at the declared paths (no git repository, no configuration). It also writes `manifest.json` and `args.json`. An eval with a `fixture` key is harness-built: it needs a repository that a harness builds, which `prep.py` cannot stage. `prep.py` skips such evals and prints `skipped N harness-built evals` with the count and ids per skill; `--include-harness-built` stages them anyway, with an empty `work` directory. If every selected eval is harness-built, it exits 2.
- `run.workflow.js` starts one subject agent per eval run, the agent under test, and then one grader agent for that eval run. The keys `subject_model` (default `opus`) and `grader_model` (default `sonnet`) in `args` set their models. The script sets the model on every agent, because an agent without a model inherits the session model (rule `modules/ai/_files/rules/model-selection.md`).
- The subject works as a dry run: it may read files and run local commands without side effects, and writes files only in its `work` directory. It lists each command that would contact or change an external system as `would_run` instead of running it. Where its skill demands a question to the user, it records the question, assumes an answer and goes on. The grader decides each expectation with evidence. It is told the subject's model alias, because the expectations on the rule "Which Model Writes" of the skill `technical-writing` depend on the model class.
- `aggregate.py` prints the rate per run and per skill, the spread between runs, and the expectations that pass in every run, in none or in some.
- `audit.py` reports a write outside `WORKSPACE_ROOT` and a read of an `evals.json` as hard violations. It lists commands that match a pattern for an external system for review; most are `--help` or `--version` of a local tool.
- `validate.py` checks format, fixtures and the fixture paths that the prompts name, and prints how many evals it saw. It accepts the optional keys `trap` and `fixture` per eval and `harness` at the top level, each a non-empty string.
- `shape-scan.py` searches `evals.json` and every fixture for the words of `--words` and for shapes of identifiers. The shapes: ticket keys, mail addresses, IPv4 addresses, host names, long ids, UUIDs, home paths, PR numbers, repository URLs and project ids. `--drafts` scans drafts laid out as `<skill>/evals.json` and `<skill>/files/`. Each finding is a candidate to read, not a verdict; invented placeholders appear too.
- `test_skill_evals.py` holds 21 tests. `just skill-evals-check` runs them and `validate.py` over `modules/ai/_files/skills`, not `shape-scan.py`.

## Run a measurement

A run is a real, billed model run; ask the owner first (`docs/ai-tooling.md`, section "Skill evals", paragraph "Before a run").

1. The subject agent gets the installed skills. If a skill changed since the last `just switch`, ask the user to run `just switch`; only the user runs it.
2. From the repository root, run `python3 -B -I scripts/skill-evals/prep.py --skills modules/ai/_files/skills --out <dir> --runs 3`. Choose for `<dir>` a new directory outside the repository, for example under `$TMPDIR`, because `prep.py` deletes it first.
3. In a Claude Code session, have the agent call the Workflow tool with `scriptPath` `scripts/skill-evals/run.workflow.js` and the JSON object in `<dir>/args.json` as `args`.
4. `python3 -B -I scripts/skill-evals/aggregate.py <result file>`. The result file is the JSON with a `result` list that the Workflow tool reports; on 2026-12-07 Claude Code stored it as `~/.claude/projects/<project>/<session>/workflows/<run id>.json`.
5. `python3 -B -I scripts/skill-evals/audit.py <transcript dir> <dir>`. The transcript dir is the "Transcript dir" that the Workflow tool prints; on 2026-12-07 it was `~/.claude/projects/<project>/<session>/subagents/workflows/<run id>/`.

## Add evals

Before new evals enter the repository, run `validate.py` and `shape-scan.py` over the skills directory, read every finding, and have a fresh agent review the evals. The full procedure is in `docs/ai-tooling.md`, section "Skill evals".

## Origin, rationale, limits

Origin: the second measurement of 2026-12-07 (`docs/ai-tooling.md`, section "Skill evals"). `run.workflow.js` derives from the script of that run. Over its stored result, `aggregate.py` gives the figures that `docs/ai-tooling.md` reports (511, 518 and 523 of 560 expectations), and `audit.py` finds no hard violation in its 474 transcripts. Result and transcripts are not in the repository; they lie in the Claude Code session data on the owner's machine.
Rationale: without the scripts in the repository, nobody can repeat the baseline; before them, `docs/ai-tooling.md` recorded the prompts, launch and result format of the measurement script as lost.
Limits:

- The grader judges a plan, not a real execution, so the rate measures planned behaviour.
- Subject and grader are Claude models; models of one family tend to favour each other's text.
- The subject gets the installed skills, not the repository. A change to a skill takes effect only after `just switch`, which only the user runs.
- The prompts are written so that the skill fits; whether an agent picks it for a vague prompt is not measured.
