# Operations: Running the Scripts

Read this before you run any script of this skill or tell the user how to run one.
Full flags: `<script> --help`; the docstring of each script is its contract.

## Quick Start

Audit all sops files and their git history (read the human summary):

```
uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/sops-audit.py --history
```

Plan a change, then hand the user the apply command that the plan prints:

```
uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/sops-plan.py add-secret secrets/app.enc.yaml app/token
# the plan ends with the --apply line; the user runs it in their own terminal
```

## Order of Work Before Any Value or Recipient Is Added

Check these two cases before you hand out any apply command for add-secret, add-recipient or move.

**The file has the flag `data-key-exposed`.** The audit or the plan reports it; the add-secret plan then refuses.
The rotate comes after the last recipient change and before any new value; if no recipient change is due, start with the rotate.
`--accept-weak-file` is never the way out:

1. If recipients must change, the user applies those changes first (`sops-add-recipient.py`, or the `updatekeys` of [migration.md](migration.md), phase 4).
2. The user runs, in their own terminal, from the repository root:
   `cd <repo root> && sops --config <repo root>/.sops.yaml rotate -i FILE` (section "Commands for the User").
3. You run the plan again; it must no longer report `data-key-exposed`.
4. Only then does a new value go into the file: the user runs the printed `--apply` command.

Why the rotate comes after the last recipient change: `updatekeys` wraps the unchanged data key for each new recipient.
So a classical recipient of an earlier revision still opens the same data key as the new PQ recipient, until `sops rotate` replaces the data key; a value written before the rotate is readable through that old revision.
A PQ hybrid recipient added after the rotate gets the new data key, which no weak recipient ever wrapped, so it needs no second rotate.
Neither `updatekeys` nor `sops rotate` nor any other re-encryption ends the exposure of values that were readable in older public revisions; only a new value from its issuer does ([migration.md](migration.md), phase 6).

**The file has PQ recipients and one classical recipient.** Any one recipient opens the file, so that classical recipient decides the verdict ([SKILL.md](../SKILL.md), mandatory rule 5). The reply follows this order:

1. Name that recipient, shortened as the audit prints it, as the one that decides the verdict.
2. Its removal must reach the file. The scripts offer no removal: the recipient leaves the creation rule in `.sops.yaml` (the user edits it, or you do after the user's yes), and the user re-encrypts the file with `sops --config <repo root>/.sops.yaml updatekeys -y FILE`, run from the repository root (section "Commands for the User").
3. The user runs the rotate command of section "Commands for the User".
4. Every value that older public revisions hold under that recipient gets a new value from its issuer ([migration.md](migration.md), phase 6).
5. You run the audit again; the classical recipient must be gone and the verdict must be PQ hybrid.

**A recipient of the target file is a plain key on disk.** Then the first reply follows this order:

1. You run `sops-plan.py add-secret` (or `move`) and report its refusal over the missing clearance row for that file and key path.
2. The same reply ends with the clearance question for that concrete key path, as [clearance-protocol.md](clearance-protocol.md), section "Per-Secret Clearance", lists it: consumer, reason, alternatives, recovery recipient.
   Ask no other question before it and do not postpone it to a later reply. The reply holds no apply command.
3. After the user's yes, the clearance row is written, you run the plan again without new flags, and a later reply gives the apply command.

## Handing Over an Apply Command

The plan prints the exact apply command as its last line. Hand it over as printed: never type an apply command yourself, never edit one, and never add a flag (overrides: [SKILL.md](../SKILL.md), mandatory rule 9).
The user runs it in their own terminal window, not through `!` ([leak-safety.md](leak-safety.md), section "Apply Route").

**The plan refuses.** Write no apply line. Say what the user must do first, with the command that the plan text names (for `data-key-exposed`, the rotate command of section "Commands for the User"), and that you run the plan again afterwards. The apply command follows only after the plan passes.

**The user asks you to run the apply.** Refuse and give both reasons:

1. A value or a confirmation code typed through the agent lands in the transcript.
2. The script's terminal output, including the confirmation code, would pass through the agent, so the code check would mean nothing: the check exists to prove that a person at the terminal read the code.

Then hand over the exact command that the plan printed, for the user's own terminal.

## Conventions

Scripts live in `${CLAUDE_SKILL_DIR}/scripts/`. Run them as `uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/<name>.py`.
Without that variable, use this skill's directory by absolute path; it is read-only.

- **Plan:** `sops-plan.py <op> ARGS` (ARGS: the arguments of the operation script), with `<op>` one of `add-secret`, `add-recipient`, `new-file`, `move`.
  A plan decrypts nothing and writes nothing; the script refuses every sops call except `--version` and an encryption probe of `{}`.
  You run the plan yourself.
- **Apply:** the operation script with the same ARGS plus `--apply`.
  The user runs it in their own terminal window ([leak-safety.md](leak-safety.md), section "Apply Route").
  The script plans again and prints a header with the absolute sops path and its version.
  Then it writes a random 4-hex-digit code to `/dev/tty` only and continues only when the user types that code back.
- **Config:** `--config PATH`, default `<repo root>/.sops.yaml`. sops runs with that flag before the subcommand and with the config directory as its working directory.
- **`--json`:** one JSON object on stdout, `{"schema": 1, ..., "exit": N}`. It never contains values. The audit has `--json` (summary) and `--json-full` (every file, revision and key path).
- **Overrides:** a plan marks each policy flag as `OVERRIDE by request: <flag>`. Only `--allow-classical REASON` carries the reason in the plan (`OVERRIDE by request: --allow-classical "<reason>"`); `--accept-weak-file`, `--accept-weaker`, `--accept-new-recipients`, `--accept-drift` and `--replace` are plain switches, so quote the user's reason in the chat next to the apply command. Add a flag only after the user asked for it in the chat and gave the reason ([SKILL.md](../SKILL.md), mandatory rule 9).
  A clearance yes for a key path is not a request for an override: after it, rerun the plan with the same flags as before, and add `--accept-new-recipients` or any other flag only if the user asked for that flag.
- **Backups:** every mutating sops call is preceded by a copy into a backup run directory. At start, each script lists leftover backup run directories and deletes none. Details: [leak-safety.md](leak-safety.md), section "Temp and Backup Files".

| Exit | Meaning |
|---|---|
| 0 | done, or nothing to do |
| 1 | audit: findings; mutating script: sops failed (message sanitized) |
| 2 | usage error, also two record files with the same marker (pass `--records FILE`) |
| 3 | channel: no `/dev/tty` for apply or value, `--stdin` while stdin is a terminal, apply without `--json` while stdout is no terminal |
| 4 | refused by policy, or the confirmation code was wrong |
| 5 | verification failed; the script restored the state where its output says so |
| 6 | tool missing or too old (sops, age plugin, git) |
| 130, 143 | stopped by SIGINT or SIGTERM; the backup run directory stays |

In one agent shell (a Claude Code Bash tool call, measured 2026-12-06, sandbox state not recorded) `/dev/tty` could not be opened; whether every agent shell lacks it is unconfirmed.
Where `/dev/tty` is missing, an `--apply` started by an agent stops with exit 3 before any sops call.
That gate is a backstop, not the rule; the rule is that agents never start `--apply`.

## The Scripts

### sops-audit.py (agent-safe, reads metadata only)

Classifies every recipient of every sops file and creation rule, and gives each file a verdict (tier, flags, data-key state).
Synopsis: `sops-audit.py [--history] [--rev REV]... [--all] [--hygiene] [--key-path PATH]... [--ledger FILE] [--records FILE] [--json | --json-full] [FILE...]`.
`--history` walks remote branches, tags and `HEAD` (`--all` adds local refs, `--rev` replaces the set) and prints the refs it scanned.
`--hygiene` reports where private keys live and whether they are plaintext, without printing key material.
Exit 1 also when 0 files were seen or a file could not be parsed. Use the human summary in the chat, not `--json-full`.

### sops-add-recipient.py

Checks a new recipient, predicts the change per file, then runs `updatekeys -y` and optionally `rotate -i`, both with `--config` as in section "Conventions".
Synopsis: `sops-add-recipient.py (--recipient STR | --recipient-file PATH) [--file SOPSFILE]... [--allow-classical REASON] [--accept-drift] [--no-probe] [--rotate] [--apply]`.
Refuses (4): a recipient that is not post-quantum (PQ) hybrid, unless `--allow-classical`; a predicted change other than adding this recipient, unless `--accept-drift`; apply while `.sops.yaml` lacks the recipient. The script never edits `.sops.yaml`; the plan prints the rule change.
If a target file has the flag `data-key-exposed` and a new value follows, see section "Order of Work Before Any Value or Recipient Is Added".
Order of work:

1. You run the plan.
2. You show the user the rule change that the plan prints and ask whether to make it. After the user's yes in the chat, you edit `.sops.yaml` as printed, or the user does. Recipient strings are public and the file holds no values.
3. You run the plan again; it must no longer print `CONFIG CHANGE NEEDED`.
4. The user runs the printed `--apply` command in their own terminal.

Recovery: on a mismatch with the prediction the script restores the file and exits 5. Without `--rotate` it prints a rotate command and the reason; hand the user the form of section "Commands for the User", not a bare `sops rotate -i`.

### sops-add-secret.py

Adds one value at a key path.
Synopsis: `sops-add-secret.py FILE KEYPATH [--stdin] [--chomp] [--type string|json] [--replace] [--accept-weak-file] [--apply]`.
Value channel: the default apply command has no `--stdin` and no value; the script asks for the value at the terminal prompt without echo, and the user types it twice.
The user runs that command in their own terminal, not through `!`.
Never pass a value as an argument or in an environment variable: the process list shows the arguments of every process to every process of the same user, and a child process inherits the environment and can read it, besides chat and shell history ([leak-safety.md](leak-safety.md), section "Value Channels").
Add a `--stdin` form only as a second option, for a value that another program writes, such as a password manager command-line tool; never feed it from `echo`, `printf` or a shell variable.
Refuses (4): key exists without `--replace`; file not PQ hybrid or flagged `data-key-exposed`, unless `--accept-weak-file`; a plain-on-disk recipient without a clearance row dated today ([clearance-protocol.md](clearance-protocol.md)).
For `data-key-exposed` the answer is the rotate step, not `--accept-weak-file`; for a plain-on-disk recipient, the clearance question in the first reply.
Both orders: section "Order of Work Before Any Value or Recipient Is Added".
Recovery: after a failed check it restores the file and exits 5; otherwise rerun.

### sops-new-file.py

Creates an encrypted file that holds an empty map, for the creation rule that matches its path.
Synopsis: `sops-new-file.py PATH [--format yaml|json] [--accept-weak-file] [--apply]`.
Refuses (4): the target exists or appears during the run; the rule is not PQ hybrid, unless `--accept-weak-file`.
Without a matching creation rule the plan prints the rule to add.
In your first reply, show that proposed `.sops.yaml` creation rule and ask whether to add it; do not edit `.sops.yaml` before the user's yes.
If the file is for a server whose key is a plain key on disk, the same reply holds three things:

1. Losing or wiping the server disk makes every value in a file whose only recipient is the server key unrecoverable.
2. You propose the creation rule only with a named PQ recovery recipient off the host next to the server key. If you know none, ask for that recovery recipient, or for the user's explicit statement that every value in the file can be re-issued. Never propose a rule that lists only the server recipient; if the plan printed one, add the recovery recipient or hold the rule back until the answer.
3. The server key belongs in the plain-key table of the environment record, and every key path later added to the file needs its own clearance ([clearance-protocol.md](clearance-protocol.md)).
Recovery: rerun; the script removes its own leftover temp files for this target and counts them as CLEANUP.

### sops-move-secret.py

Copies a value from the source file (SRC) to the destination file (DST), verifies it in memory by digest, then removes it from SRC unless `--copy`.
Synopsis: `sops-move-secret.py SRC KEYPATH DST [DST_KEYPATH] [--copy] [--replace] [--accept-weaker] [--accept-new-recipients] [--accept-weak-file] [--apply]`.
Refuses (4) in four cases:
- DST gives read access to recipients that cannot read SRC, unless `--accept-new-recipients`;
- DST is weaker or not comparable, unless `--accept-weaker`;
- DST is not PQ hybrid or is flagged `data-key-exposed`, unless `--accept-weak-file`;
- the plain-key gate, as for add-secret.
If a recipient of DST is a plain key on disk, the move needs the clearance of the key path for DST.
This holds also when the plan reports only new readers; ask as for add-secret, before any apply command.
Recovery: rerun. A rerun after an interruption reports "already moved" (exit 0) when SRC lacks the key and DST has it.

### sops-plan.py

Runs the plan of one operation: `sops-plan.py {add-secret|add-recipient|new-file|move} ARGS`. It has no `--apply`. Exit codes as the operation.

## After Each Operation

1. If the repository is read through a Nix flake, run `git add -N <path>` for a new file; a flake ignores untracked files.
2. Declare the consumer of a new key path, for example a sops-nix secret entry. A key path without a consumer is dead weight.
3. If the operation stored a rotated value, ask the user to clear the key name for the ledger first ([SKILL.md](../SKILL.md), mandatory rule 10); add the ledger row only after that yes ([migration.md](migration.md), section "Ledger").
4. If the plan said a rotation is due, print the rotate command of section "Commands for the User" (or `sops-add-recipient.py … --rotate --apply`) for the user. The user runs it in their own terminal after the last `updatekeys` and before a new value goes into the file.
5. Run the audit again and compare the verdict with the plan.

## Commands for the User

When you hand the user a sops command directly, not through a script, write it to run from the repository root and name the config explicitly.
`--config` is a global flag of sops and stands before the subcommand:

```
cd <repo root>
sops --config <repo root>/.sops.yaml updatekeys -y FILE
sops --config <repo root>/.sops.yaml rotate -i FILE
```

Without `--config`, `updatekeys` takes the rules of the first `.sops.yaml` in the current directory or its parents, and from another directory it can remove a recipient ([sops-cli-facts.md](sops-cli-facts.md), section "Flags and Config Lookup").
The scripts print the rotate command in this form: `cd <repo root> && sops --config <repo root>/.sops.yaml rotate -i FILE`.
If a script prints a bare `sops rotate -i` or `sops updatekeys`, hand the user the form above instead.

Recovery after an `updatekeys` from the wrong directory:

1. The user restores the ciphertext with `git restore FILE`.
2. The user runs the command again from the repository root, with `--config` before the subcommand.
3. You run `uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/sops-audit.py FILE` yourself and compare its recipients with the creation rule; report any difference. This is a step of the recovery, not an offer.

## Origin, Rationale, Limits

Origin: the user request of 2026-12-06 (tools that add, create and move secrets without a leak into the context).
The plan and apply split, the tty code and the exit codes come from the design of 2026-12-06 and its reviews; the order of work for `.sops.yaml` and the override reasons from the cold review of the same day.
The clearance question before the apply command for add-secret and move comes from the eval run of 2026-12-06, as do the prompt as the default value channel and the key-name clearance before a ledger row.
The explicit `--config` in commands for the user comes from the review of 2026-12-06 and the measured config lookup in [sops-cli-facts.md](sops-cli-facts.md).
From the eval run of 2026-12-07: the rotate step before any new value for `data-key-exposed` (an answer to a value task started with `sops-add-recipient.py`; the review of 2026-12-07 fixed the order: last recipient change, then the rotate, then the value), the clearance question as the end of the first reply (answers postponed it or asked other questions first), no override after a clearance yes (an answer added `--accept-new-recipients`), why neither an argument nor an environment variable carries a value, the proposed creation rule in the first reply for a new file, and the audit after the recovery of a wrong-directory `updatekeys`.
From the second eval run of 2026-12-07: the hand-over of the printed apply command unchanged (an answer wrote its own apply line), the two reasons for refusing to run the apply (answers gave one), what to say when the plan refuses (an answer invented an apply line), the removal of a single classical recipient through `.sops.yaml` and `updatekeys` (answers did not name the recipient or offered a removal the scripts lack), the data key carried over to a new PQ recipient, the recovery recipient in a new server file's creation rule (answers proposed a rule with the server key alone), and the audit as a step of the wrong-directory recovery (answers offered it).
Rationale: a plan that cannot decrypt is safe for an agent to run.
The apply needs the user's terminal, so a value and the confirmation code never pass through the agent.
Distinct exit codes let a caller tell a refusal from a failure from a missing tool.
A move into a server file gives the value to a plain key on disk just as an add does, so both need the clearance.
A command with an explicit config cannot pick up the rules of another `.sops.yaml` by accident.
A value written before the rotate sits under a data key that older public revisions wrap for a classical recipient, so the rotate comes first.
A clearance answers whether a plain key may read one key path; it says nothing about the case an override flag exists for.
An apply command the agent types or edits is no longer the one the plan checked.
A file whose only recipient is a server key dies with the server disk, so the recovery recipient belongs in the rule from the start.
Limits: the tty gate holds only where the agent has no `/dev/tty`; an unsandboxed agent shell is unconfirmed, so the rule stays. The scripts trust `PATH`.
They cover YAML and JSON sops files; dotenv, ini and binary files are untested.
