#!/usr/bin/env python3
"""Validate the evals of the own skills: format, fixtures and the paths prompts name.

usage: validate.py SKILLS_DIR

Checks every SKILLS_DIR/<skill>/evals/evals.json:
  - top level has exactly "skill_name" (equal to the folder) and "evals";
  - ids run 1..n without gaps; eval_name is lower-case words joined by hyphens;
  - prompt and expected_output are non-empty; expectations are a non-empty list of
    non-empty strings; no unknown keys;
  - every file in "files" exists below the skill, and every file below evals/files/
    is declared by some eval (an orphan fixture is dead weight);
  - every evals/files/... path a prompt names is declared (a directory counts when a
    declared file lies below it) and exists.

It prints how many evals it saw: "0 problems" over 0 evals proves nothing.
Exit codes: 0 clean; 1 problems found; 2 no evals.json found or wrong usage.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

EVAL_KEYS = {"id", "eval_name", "prompt", "expected_output", "files", "expectations"}
NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# matches:  Lies evals/files/example-shop/devenv.nix.  ->  "evals/files/example-shop/devenv.nix"
PROMPT_PATH_RE = re.compile(r"evals/files/[\w./-]+")


def check_skill(skills_dir: str, skill: str, doc: dict) -> list[str]:
    problems: list[str] = []
    if set(doc) != {"skill_name", "evals"}:
        problems.append(f"{skill}: top-level keys are {sorted(doc)}")
    if doc.get("skill_name") != skill:
        problems.append(f"{skill}: skill_name is {doc.get('skill_name')!r}")
    evals = doc.get("evals") or []
    ids = [e.get("id") for e in evals]
    if ids != list(range(1, len(ids) + 1)):
        problems.append(f"{skill}: ids are {ids}, expected 1..{len(ids)}")
    declared: set[str] = set()
    for ev in evals:
        tag = f"{skill}#{ev.get('id')}"
        extra = set(ev) - EVAL_KEYS
        if extra:
            problems.append(f"{tag}: unknown keys {sorted(extra)}")
        missing = EVAL_KEYS - set(ev)
        if missing:
            problems.append(f"{tag}: missing keys {sorted(missing)}")
            continue
        if not NAME_RE.fullmatch(str(ev["eval_name"])):
            problems.append(f"{tag}: eval_name {ev['eval_name']!r}")
        for key in ("prompt", "expected_output"):
            if not str(ev[key]).strip():
                problems.append(f"{tag}: {key} is empty")
        exps = ev["expectations"]
        if not (isinstance(exps, list) and exps and all(isinstance(x, str) and x.strip() for x in exps)):
            problems.append(f"{tag}: expectations must be a non-empty list of non-empty strings")
        for rel in ev["files"]:
            declared.add(rel)
            if not os.path.isfile(os.path.join(skills_dir, skill, rel)):
                problems.append(f"{tag}: declared file {rel} does not exist")
        for path in (p.rstrip(".,;:") for p in PROMPT_PATH_RE.findall(ev["prompt"])):
            named = path in ev["files"] or any(f.startswith(path.rstrip("/") + "/") for f in ev["files"])
            if not named:
                problems.append(f"{tag}: prompt names {path}, which no declared file matches")
            elif not os.path.exists(os.path.join(skills_dir, skill, path)):
                problems.append(f"{tag}: prompt names {path}, which does not exist")
    root = os.path.join(skills_dir, skill)
    for found in glob.glob(os.path.join(root, "evals", "files", "**", "*"), recursive=True):
        rel = os.path.relpath(found, root)
        if os.path.isfile(found) and rel not in declared:
            problems.append(f"{skill}: fixture {rel} is declared by no eval")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    skills_dir = argv[0]
    paths = sorted(glob.glob(os.path.join(skills_dir, "*", "evals", "evals.json")))
    if not paths:
        print(f"no evals.json below {skills_dir}", file=sys.stderr)
        return 2
    problems: list[str] = []
    n_evals = n_exp = 0
    for path in paths:
        skill = path.split(os.sep)[-3]
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except ValueError as exc:
            problems.append(f"{skill}: not JSON: {exc}")
            continue
        problems += check_skill(skills_dir, skill, doc)
        n_evals += len(doc.get("evals") or [])
        n_exp += sum(len(e.get("expectations") or []) for e in doc.get("evals") or [] if isinstance(e, dict))
    print(f"{len(paths)} skills, {n_evals} evals, {n_exp} expectations, {len(problems)} problems")
    for p in problems:
        print(" ", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
