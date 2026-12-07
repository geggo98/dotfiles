#!/usr/bin/env python3
"""Summarise the result of run.workflow.js: pass rates, spread between runs, unstable expectations.

usage: aggregate.py RESULT.json [--tsv FILE] [--json FILE]

RESULT.json is the task output of the workflow ({"result": [...]}) or the bare list.
Each entry holds skill, id, run, skills_loaded and results[{text, passed, basis, evidence}].

Prints
  - the pass rate per run and the evals that passed completely,
  - the pass rate per skill and run, and how often the skill was loaded on its own,
  - how many expectations pass in every run, in none and in some (unstable),
  - the expectations that fail in every run: these are the candidates for a real weakness
    of the skill or a fault of the eval, so read them before you read the averages.
--tsv writes one row per eval, --json the lists of never-passing and unstable expectations.

A run that failed (entry with "failed": true) is counted and reported, never dropped
silently. Exit codes: 0 ok; 1 failed entries present; 2 unreadable input or wrong usage.
"""

from __future__ import annotations

import collections
import json
import statistics
import sys


def load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data["result"] if isinstance(data, dict) else data


def rate(entries: list[dict]) -> tuple[int, int]:
    passed = sum(e["passed"] for x in entries for e in x["results"])
    total = sum(len(x["results"]) for x in entries)
    return passed, total


def summarise(rows: list[dict]) -> dict:
    ok = [x for x in rows if not x.get("failed")]
    failed = [x for x in rows if x.get("failed")]
    runs = sorted({x["run"] for x in ok})
    per_run = {}
    for r in runs:
        xs = [x for x in ok if x["run"] == r]
        p, t = rate(xs)
        full = sum(1 for x in xs if all(e["passed"] for e in x["results"]))
        per_run[r] = {"passed": p, "total": t, "full": full, "evals": len(xs)}
    skills: dict[str, dict] = {}
    for s in sorted({x["skill"] for x in ok}):
        xs = [x for x in ok if x["skill"] == s]
        by_run = {r: rate([x for x in xs if x["run"] == r]) for r in runs}
        skills[s] = {
            "evals": len({x["id"] for x in xs}),
            "rates": {r: (p / t if t else 0.0) for r, (p, t) in by_run.items()},
            "loaded": sum(1 for x in xs if s in x["skills_loaded"]) / len(xs),
            "not_observable": sum(1 for x in xs for e in x["results"] if e["basis"] == "not_observable"),
        }
    outcomes: dict[tuple[str, int, int], list[bool]] = collections.defaultdict(list)
    texts: dict[tuple[str, int, int], str] = {}
    for x in ok:
        for i, e in enumerate(x["results"]):
            key = (x["skill"], x["id"], i)
            outcomes[key].append(e["passed"])
            texts[key] = e["text"]
    never = [k for k, v in outcomes.items() if not any(v)]
    always = [k for k, v in outcomes.items() if all(v)]
    unstable = [k for k, v in outcomes.items() if any(v) and not all(v)]
    return {"failed": failed, "per_run": per_run, "skills": skills, "never": sorted(never),
            "always": len(always), "unstable": sorted(unstable), "texts": texts,
            "n_expectations": len(outcomes), "rows": ok}


def report(s: dict) -> str:
    out = []
    if s["failed"]:
        out.append(f"FAILED ENTRIES: {len(s['failed'])} (" + ", ".join(x.get("key", "?") for x in s["failed"][:8]) + ")")
    rates = []
    for r, d in s["per_run"].items():
        rates.append(d["passed"] / d["total"])
        out.append(f"run {r}: {d['passed']}/{d['total']} = {d['passed'] / d['total']:.1%}; "
                   f"evals fully passed {d['full']}/{d['evals']}")
    if len(rates) > 1:
        out.append(f"mean {statistics.mean(rates):.1%}, spread {max(rates) - min(rates):.1%}")
    runs = list(s["per_run"])
    out.append("")
    out.append(f"{'skill':22}{'evals':>6}" + "".join(f"{'run' + str(r):>7}" for r in runs) + f"{'mean':>7}{'loaded':>8}{'not-obs':>8}")
    for name, d in s["skills"].items():
        mean = statistics.mean(d["rates"].values())
        out.append(f"{name:22}{d['evals']:>6}" + "".join(f"{d['rates'][r]:>7.0%}" for r in runs)
                   + f"{mean:>7.0%}{d['loaded']:>8.0%}{d['not_observable']:>8}")
    n = s["n_expectations"]
    out.append("")
    out.append(f"{n} expectations: {s['always']} pass in every run, {len(s['never'])} in none, "
               f"{len(s['unstable'])} in some")
    out.append("")
    out.append("fail in every run:")
    for skill, ident, i in s["never"]:
        out.append(f"  {skill}#{ident} expectation {i + 1}: {s['texts'][(skill, ident, i)][:150]}")
    return "\n".join(out)


def write_tsv(s: dict, path: str) -> None:
    by_eval: dict[tuple[str, int], dict[int, list[bool]]] = collections.defaultdict(dict)
    for x in s["rows"]:
        by_eval[(x["skill"], x["id"])][x["run"]] = [e["passed"] for e in x["results"]]
    runs = list(s["per_run"])
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("skill\tid\texpectations\t" + "\t".join(f"run{r}" for r in runs) + "\tmean\n")
        for (skill, ident), d in sorted(by_eval.items()):
            n = len(next(iter(d.values())))
            passed = [sum(d[r]) if r in d else None for r in runs]
            done = [p for p in passed if p is not None]
            fh.write(f"{skill}\t{ident}\t{n}\t" + "\t".join("" if p is None else str(p) for p in passed)
                     + f"\t{sum(done) / (len(done) * n):.2f}\n")


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    path, tsv, js = argv[0], None, None
    rest = iter(argv[1:])
    for a in rest:
        if a == "--tsv":
            tsv = next(rest, None)
        elif a == "--json":
            js = next(rest, None)
        else:
            print(f"unknown argument {a!r}", file=sys.stderr)
            return 2
    try:
        rows = load(path)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return 2
    s = summarise(rows)
    if not s["rows"]:
        print("no completed run in the input", file=sys.stderr)
        return 2
    print(report(s))
    if tsv:
        write_tsv(s, tsv)
    if js:
        with open(js, "w", encoding="utf-8") as fh:
            json.dump({"never": [list(k) for k in s["never"]], "unstable": [list(k) for k in s["unstable"]]}, fh)
    return 1 if s["failed"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
