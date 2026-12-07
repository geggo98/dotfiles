#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""sops-plan.py: plan-only entry for the mutating operations; the only one agents may run without approval.

Usage:
  sops-plan.py {add-secret|add-recipient|new-file|move} ARGS...

ARGS are the arguments of the operation script (sops-add-secret.py, sops-add-recipient.py, sops-new-file.py,
sops-move-secret.py), without --apply (this entry has no such option). It loads the operation by path, sets
sopslib.PLAN_ONLY (run_sops then refuses every sops call except `--version` and the encryption probe of `{}`),
runs the operation's plan() and prints it. The plan names the exact apply command for the user's own terminal.
Nothing is decrypted or written. Exit codes are those of the operation; 2 for an unknown operation.
"""
import os
import sys

if not sys.flags.isolated:  # isolation guard (design 0.11)
	os.execve(sys.executable, [sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]],
	          {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)

import importlib.util

import sopslib as L

OPS = {"add-secret": "sops-add-secret.py", "add-recipient": "sops-add-recipient.py", "new-file": "sops-new-file.py", "move": "sops-move-secret.py"}


def main(argv: list[str]) -> int:
	if not argv or argv[0] not in OPS:
		print("usage: sops-plan.py {" + "|".join(OPS) + "} ARGS...", file=sys.stderr)
		return L.EXIT_USAGE
	L.PLAN_ONLY = True  # before the operation module loads: it shares this sopslib instance
	spec = importlib.util.spec_from_file_location("op_" + argv[0].replace("-", "_"), os.path.join(HERE, OPS[argv[0]]))
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	ns = mod.build_parser(plan_only=True).parse_args(argv[1:])
	return mod.plan(ns).emit(ns.json)


if __name__ == "__main__":
	try:
		sys.exit(main(sys.argv[1:]))
	except L.ChannelError as e:
		print(f"channel: {e}", file=sys.stderr)
		sys.exit(L.EXIT_CHANNEL)
	except L.Refused as e:
		print(f"refused: {e}", file=sys.stderr)
		sys.exit(e.code)
	except L.SopsError as e:
		print(f"sops: {e}", file=sys.stderr)
		sys.exit(e.rc)
	except Exception as e:  # never print exception text: it could carry data
		print(type(e).__name__, file=sys.stderr)
		sys.exit(1)
