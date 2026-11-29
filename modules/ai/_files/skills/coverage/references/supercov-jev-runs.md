# Supercov Jev Runs

Read this before you estimate what an online Supercov call will send or cost, or before you rely on a Jev verdict. The online gate and its exit codes: `supercov-online.md`. The record of what a call sent: `supercov-usage.md`.

Jev's "assertion coverage" is a model's judgement, not a run of mutated code: right on 69 of 78 sampled statements (about 88 %) on four JavaScript/TypeScript projects (`+supercov docs assertions`, v4.28.0, read 2026-11-27; vendor figure). It does not replace a mutation tool (skill `testing`).

## Measured Runs, 2026-11-28

Approval: the user allowed sending code of one public test project to Jev on 2026-11-28. That approval covered these measurements only. It is not a standing approval for any other code: every session still asks the Jev question (SKILL.md).

Setup: the real wrapper, host option on, key from the sops file, `SUPERCOV_JEV=ask`, Supercov 4.28.0, model `typesafe/jev-1.13` through OpenRouter. Each call except the repeated one first ran as a dry run, then with `--approved`. Supercov prints the dry-run estimate on stderr for `quality` and `security`, on stdout for `assess`. Token counts and costs are Supercov's own figures; the OpenRouter bill was not read.

| Call | Dry-run estimate | Approved call |
|---|---|---|
| `quality` of one Python file (468 lines, 20,883 bytes) | 1 request, about 9,544 input tokens ($0.0004) | 7,570 input and 218 output tokens ($0.0003); "Quality weak (3.9/10) over 1 file" |
| the same `quality` again | – | 0 input tokens ($0.0000), 7,570 answered from the cache; the one file `cached` |
| `quality` of a Java directory (8 files, 68,442 bytes) | 8 requests, about 37,890 input tokens ($0.0016) | 30,337 input and 1,744 output tokens ($0.0013) |
| `security` of a Java directory (19 files, 111,262 bytes) | 19 requests, about 100,174 input tokens ($0.0042), follow-up questions not counted | 81,755 input and 4,465 output tokens ($0.0034); "0 of 19 files flagged, 19 clean" |
| `runs <id> assertions assess` on a run of the Python file (182 executed statements) | first round 14 requests, about 39,121 input tokens ($0.0016); at most 51 requests, about 255,390 ($0.0107) | 35 requests, 89,927 input tokens, $0.0038; 2 files sent as context (the source file and its test); "91.2% asserted (166 of 182 executed statements)" |

For `assess`, Supercov's estimate gives "the first round and the most the pass can send, which is what it sends when no test is judged to catch anything" (`+supercov docs assertions`, v4.28.0, read 2026-11-28): the first round is the requests sent at the start, and further requests follow only as Jev's answers require.

So the OpenRouter route works end to end for all three Jev commands (`quality`, `security`, `assess`). For `quality` and `security`, the dry-run estimate was 1.2 to 1.3 times the input tokens counted afterwards; for `assess`, the tokens fell between the first round and the most. The estimates assume nothing is cached. `+supercov quality file <file>`, offline, read the saved snapshot without key or network (exit 0). The online log of the first calls held the dry-run and the approved line, mode 0600, with no key, source or repository name. The snapshots of these calls, anonymised, are the test fixtures in `modules/_files/supercov/fixtures/`; their provenance is the docstring of `anonymise.py` there. Not measured: a `security` call that flags a file (its follow-up questions cost extra), `quality patch`, `security patch`.

A repeated `runs <id> assertions assess` on the run of this measurement, on 2026-11-29, reused all answers: 0 requests, 0 input tokens, 0 US dollars (`answersReused` 330, wrapper docstring). That is why the usage record must not count its files as sent: it marks them `cached` when `summary.requests` is 0 (`supercov-usage-lanes.md`, "`assess` and `cached`").

**OpenRouter's price.** On 2026-11-28, OpenRouter's public model list (a saved copy in the shape of `https://openrouter.ai/api/v1/models`, 476 models; how it was fetched was not recorded) had no `typesafe/jev-1.13`, the model used, only `typesafe/jev-router` with price -1 for prompt and completion (no stated price). The OpenRouter bill was not read, so `est_usd` in the usage record stays an estimate.
