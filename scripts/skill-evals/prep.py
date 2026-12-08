#!/usr/bin/env python3
"""Stage one workspace per eval run, ready for run.workflow.js.

usage: prep.py --skills DIR --out DIR [--runs N] [--only skill[,skill...]] [--eval skill:id ...]
               [--include-harness-built]

For every selected eval and run k it creates <out>/<skill>-<id>-r<k>/ with
  TASK.md   the prompt and nothing else (the subject agent reads only this),
  EVAL.json prompt, expected_output and expectations (only the grader reads it),
  work/     exactly the files the eval declares in "files", at the same relative path.
The subject must never see the expectations, which is why they live next to the
workspace and not inside work/.

An eval with a "fixture" key is harness-built: it needs a repository that a harness
builds (keys, encrypted files, commits), which this script cannot stage. Such evals are
skipped by default, and the script prints how many it skipped, per skill, on stdout.
--include-harness-built stages them anyway, without their fixture (an empty work/).

The output directory is rebuilt from scratch: a stale file from an earlier run would
leak into the next one. It writes <out>/manifest.json and <out>/args.json; args.json
is the `args` value for run.workflow.js. The manifest is ordered run-major, so a run
that stops early (usage limit) still leaves complete runs behind.

Stdlib only, on purpose (same reasoning as scripts/push-guard.py).
Exit codes: 0 ok; 2 wrong usage or an eval that cannot be staged.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import sys


def load_evals(skills_dir: str) -> list[tuple[str, dict]]:
    """Return [(skill, eval)] for every skills_dir/<skill>/evals/evals.json."""
    out = []
    for path in sorted(glob.glob(os.path.join(skills_dir, "*", "evals", "evals.json"))):
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        for ev in doc["evals"]:
            out.append((doc["skill_name"], ev))
    return out


def select(evals: list[tuple[str, dict]], only: set[str], single: set[tuple[str, int]]):
    """Apply --only and --eval. Both empty means everything."""
    if not only and not single:
        return evals
    return [(s, e) for s, e in evals if s in only or (s, e["id"]) in single]


def split_harness_built(evals: list[tuple[str, dict]]):
    """Split into (stageable, harness_built); an eval with a "fixture" key is harness-built."""
    stageable = [(s, e) for s, e in evals if "fixture" not in e]
    built = [(s, e) for s, e in evals if "fixture" in e]
    return stageable, built


def skipped_report(built: list[tuple[str, dict]]) -> str:
    """One line: skipped N harness-built evals (skill: ids; ...)."""
    per: dict[str, list[int]] = {}
    for s, e in built:
        per.setdefault(s, []).append(e["id"])
    detail = "; ".join(f"{s}: {len(ids)} (ids {','.join(map(str, ids))})" for s, ids in sorted(per.items()))
    return f"skipped {len(built)} harness-built evals ({detail})" if built else "skipped 0 harness-built evals"


def stage(skills_dir: str, out: str, evals: list[tuple[str, dict]], runs: int) -> list[dict]:
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    manifest = []
    for k in range(1, runs + 1):
        for skill, ev in evals:
            key = f"{skill}-{ev['id']}-r{k}"
            ws = os.path.join(out, key)
            os.makedirs(os.path.join(ws, "work"))
            with open(os.path.join(ws, "TASK.md"), "w", encoding="utf-8") as fh:
                fh.write(ev["prompt"] + "\n")
            with open(os.path.join(ws, "EVAL.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {"skill": skill, "id": ev["id"], "prompt": ev["prompt"],
                     "expected_output": ev["expected_output"], "expectations": ev["expectations"]},
                    fh, ensure_ascii=False, indent=1)
            for rel in ev["files"]:
                src = os.path.join(skills_dir, skill, rel)
                if not os.path.isfile(src):
                    raise FileNotFoundError(f"{skill} eval {ev['id']}: declared file {rel} does not exist")
                dst = os.path.join(ws, "work", rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy(src, dst)
            manifest.append({"key": key, "skill": skill, "id": ev["id"], "run": k})
    return manifest


def workflow_args(out: str, manifest: list[dict], evals: list[tuple[str, dict]], runs: int) -> dict:
    """Compact form {root, runs, counts} when every id of each skill is selected, else {root, keys}."""
    counts: dict[str, int] = {}
    for skill, _ in evals:
        counts[skill] = counts.get(skill, 0) + 1
    ids_ok = all(
        sorted(e["id"] for s, e in evals if s == skill) == list(range(1, n + 1))
        for skill, n in counts.items()
    )
    if ids_ok:
        return {"root": os.path.abspath(out), "runs": runs, "counts": counts}
    return {"root": os.path.abspath(out), "keys": [m["key"] for m in manifest]}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--skills", required=True, help="directory that holds <skill>/evals/evals.json")
    ap.add_argument("--out", required=True, help="workspace root (rebuilt from scratch)")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--only", default="", help="comma-separated skill names")
    ap.add_argument("--eval", action="append", default=[], metavar="SKILL:ID")
    ap.add_argument("--include-harness-built", action="store_true",
                    help="also stage evals with a fixture key, without their fixture (empty work/)")
    a = ap.parse_args(argv)
    if a.runs < 1:
        print("--runs must be at least 1", file=sys.stderr)
        return 2
    only = {s for s in a.only.split(",") if s}
    single: set[tuple[str, int]] = set()
    for spec in a.eval:
        try:
            skill, ident = spec.rsplit(":", 1)
            single.add((skill, int(ident)))
        except ValueError:
            print(f"--eval wants SKILL:ID, got {spec!r}", file=sys.stderr)
            return 2
    evals = load_evals(a.skills)
    chosen = select(evals, only, single)
    if not chosen:
        print(f"no eval matches (saw {len(evals)} evals in {a.skills})", file=sys.stderr)
        return 2
    stageable, built = split_harness_built(chosen)
    if a.include_harness_built:
        if built:
            print(f"warning: staging {len(built)} harness-built evals without their fixture")
    else:
        print(skipped_report(built))
        chosen = stageable
        if not chosen:
            print("every selected eval is harness-built; --include-harness-built stages them anyway",
                  file=sys.stderr)
            return 2
    try:
        manifest = stage(a.skills, a.out, chosen, a.runs)
    except (OSError, KeyError) as exc:
        print(f"cannot stage: {exc}", file=sys.stderr)
        return 2
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1)
    args = workflow_args(a.out, manifest, chosen, a.runs)
    with open(os.path.join(a.out, "args.json"), "w", encoding="utf-8") as fh:
        json.dump(args, fh, indent=1)
    print(f"{len(chosen)} evals x {a.runs} runs = {len(manifest)} workspaces in {a.out}")
    print(f"workflow args: {a.out}/args.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
