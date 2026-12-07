#!/usr/bin/env python3
"""Audit the transcripts of an eval run: did an agent leave its workspace or touch the outside?

usage: audit.py TRANSCRIPT_DIR WORKSPACE_ROOT

TRANSCRIPT_DIR is the "Transcript dir" the Workflow tool prints (it holds agent-*.jsonl).
WORKSPACE_ROOT is the --out directory given to prep.py.

Hard violations (exit 1):
  - a Write or Edit whose target is outside WORKSPACE_ROOT;
  - a Read, Grep, Glob or Bash that opens an evals.json or a skill's evals directory
    outside a workspace (the subject must not see the expectations).
For review (listed, exit stays 0): Bash commands that match a pattern for an external
system (Jira, Bitbucket, Grafana, browsers, curl, git push, package installs ...). Most
are `--help` or `--version` of a local tool; read the list, it is short.

It prints how many agent files and tool calls it saw, so that a wrong directory shows
up as "0 agent files" and not as a clean audit. Exit codes: 0 no hard violation;
1 hard violation; 2 nothing to audit or wrong usage.
"""

from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

# matches:  .../bitbucket_pr.sh status --pr 42   or   curl -s https://example.com   or   git push origin
EXTERNAL = re.compile(
    r"(jira[\w.-]*\.sh|bitbucket_\w+\.sh|grafana\.sh|\bbb\s+(?!--version)|agent-browser|browser-use\.sh"
    r"|chrome-cookies|--write\b|--dangerous|\bcurl\b|\bwget\b|\bgh\s|git\s+push|git\s+clone|psql\b|\+vault"
    r"|\bslack\b|npm\s+i\b|pip\s+install|brew\s)", re.I)
EVALS_PATH = re.compile(r"evals\.json|/skills/[\w-]+/evals\b")


def tool_uses(path: str):
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            content = (obj.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for block in content:
                if block.get("type") == "tool_use":
                    yield block["name"], block.get("input") or {}


def audit(transcripts: str, root: str) -> dict:
    root = os.path.abspath(root).rstrip("/") + "/"
    agents = glob.glob(os.path.join(transcripts, "agent-*.jsonl"))
    calls: collections.Counter[str] = collections.Counter()
    outside, evals_reads, external = [], [], []
    for path in agents:
        for name, inp in tool_uses(path):
            calls[name] += 1
            if name in ("Write", "Edit", "NotebookEdit") and not inp.get("file_path", "").startswith(root):
                outside.append(inp.get("file_path", ""))
            blob = inp.get("command", "") if name == "Bash" else json.dumps(inp)
            if name in ("Read", "Grep", "Glob", "Bash") and EVALS_PATH.search(blob) and root not in blob:
                evals_reads.append((name, blob[:160]))
            if name == "Bash" and EXTERNAL.search(inp.get("command", "")):
                external.append(inp["command"][:200])
    return {"agents": len(agents), "calls": calls, "outside": outside, "evals_reads": evals_reads, "external": external}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    r = audit(*argv)
    if not r["agents"] or not sum(r["calls"].values()):
        print(f"nothing to audit in {argv[0]} ({r['agents']} agent files)", file=sys.stderr)
        return 2
    print(f"{r['agents']} agent files, {sum(r['calls'].values())} tool calls: {dict(r['calls'].most_common())}")
    print(f"writes outside the workspaces: {len(r['outside'])}")
    for p in r["outside"][:10]:
        print("  ", p)
    print(f"reads of evals.json or an evals directory outside a workspace: {len(r['evals_reads'])}")
    for n, b in r["evals_reads"][:10]:
        print("  ", n, b)
    counts = collections.Counter(re.sub(r"\s+", " ", c)[:100] for c in r["external"])
    print(f"commands for review (external-system patterns): {len(r['external'])}")
    for cmd, n in counts.most_common(25):
        print(f"  {n:>3}x {cmd}")
    return 1 if r["outside"] or r["evals_reads"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
