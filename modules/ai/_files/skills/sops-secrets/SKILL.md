---
name: sops-secrets
description: "Audit sops recipients for post-quantum strength (PQ hybrid, RSA >= 4096, EC above 256 bit), walk the git history for harvest-now-decrypt-later exposure and a carried-over data key, and plan a new secret, a new recipient, a new file or a move between files without any value reaching the context (the user applies). Also: where a private key or backup key lives, clearance for a plain key on a server, how sops-nix finds identities at activation, and the migration to PQ recipients with a rotation ledger and a watch list. Triggers: sops, .sops.yaml, *.enc.yaml, sops-nix, age, age1pq1, age1tagpq1, post-quantum, recipient, updatekeys, rotate, Secure Enclave, YubiKey, key on disk, secret rotation. Not for: secrets stored in HashiCorp Vault, agenix, git-crypt, 1Password item management (sops files wrapped by Vault transit or cloud KMS are covered)."
allowed-tools: Read(references/*) Bash(${CLAUDE_SKILL_DIR}/scripts/sops-audit.py *) Bash(uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/sops-audit.py *) Bash(${CLAUDE_SKILL_DIR}/scripts/sops-plan.py *) Bash(uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/sops-plan.py *)
metadata:
  inspired-by:
    - "https://github.com/aldoborrero/skills/tree/main/skills/nix-sops-secrets (MIT, ideas only, no text copied)"
---

# SOPS Secrets

This skill checks how strong sops recipients are against quantum attacks (post-quantum, PQ) and prepares changes to sops files, without decrypting anything in the agent.
How to run the scripts: [operations.md](references/operations.md).

## Mandatory Rules

1. Never decrypt in the agent: no `sops -d`, `decrypt`, `edit`, `exec-env`, `exec-file` or `--extract`, no reading of sops-nix outputs (`/run/secrets`, the Home Manager secrets directory), no `op read` of a secret.
2. Treat as secret a value, its hash, its prefix, a length derived from the plaintext, and every private key or identity file (any `keys.txt`, `*.key`, `id_*`, age identity, file under a sops key directory): never `Read`, `Grep`, `cat`, `head` or hash such a file, also not to check what is in it (use `sops-audit.py --hygiene`), nor the `data:` lines of `*.enc.yaml`; never quote `ENC[...]`. Key names, recipients and the length an `ENC[...]` string shows are public.
3. Never accept a value in the chat; treat every pasted one as real and exposed: the user revokes it at its issuer and gets a new one before any value goes into the file; say so without hedging, never repeat, quote or shorten any part of it; call it "the value you pasted".
4. Run `sops-plan.py` yourself; it prints the exact `--apply` command, which you hand over unchanged (never type or edit one) for the user's own terminal window; never run `--apply`, never suggest `!` for it.
5. Rate a file with one key group by its weakest recipient: any one recipient of a group opens it.
6. After the last `updatekeys` and before a new value goes into the file, print `sops --config <repo root>/.sops.yaml rotate -i FILE`, to run from the repository root (or `sops-add-recipient.py … --rotate --apply`) for the user's own terminal; until then, a classical recipient of an older revision opens the same data key as a new PQ recipient; old git revisions stay readable until the issuer gives a new value.
7. A plain private key on disk only through [clearance-protocol.md](references/clearance-protocol.md): every key path, every time, also an add or move into a file it opens; run the plan, then end your first reply with the clearance question; the apply command only in a later message, after the user's yes.
8. Treat an empty audit ("0 files seen") as a failure.
9. Use an override flag (`--allow-classical`, `--accept-…`, `--replace`) only after the user asked for it in the chat with a reason; quote that reason next to the apply command; never add one to make a refusal go away; a clearance yes is no such request.
10. Key names from the audit go into a commit or document only with the user's clearance.

Origin, rationale and limits: [mandatory-rules-rationale.md](references/mandatory-rules-rationale.md).

## Start Here

- Tiers and flags: [recipient-classes.md](references/recipient-classes.md#tiers-at-a-glance).
- Quick start: [operations.md](references/operations.md#quick-start).
- Before you assume hosts, keys or files: [environment-discovery.md](references/environment-discovery.md).

## Where to Read Next

| Task trigger | Read |
|---|---|
| Classify a recipient, read a verdict, key groups, what history exposure means | [recipient-classes.md](references/recipient-classes.md) |
| Run a script: flags, exit codes, plan and apply, recovery | [operations.md](references/operations.md) |
| Choose where a private key or backup key lives | [key-storage.md](references/key-storage.md) |
| A plain private key must stay on a host (server key) | [clearance-protocol.md](references/clearance-protocol.md) |
| sops-nix fails at activation, identity options, plugins and PATH | [sops-nix-activation.md](references/sops-nix-activation.md) |
| Which secrets need rotation, ledger, migration order, watch list | [migration.md](references/migration.md) |
| A secret value is asked for or appeared, the user pasted sops output or an error, value channels, temp and backup files | [leak-safety.md](references/leak-safety.md) |
| Why sops did something unexpected: config lookup, recipient drift after `updatekeys`, in-place writes, data key | [sops-cli-facts.md](references/sops-cli-facts.md) |
| A repository's hosts, keys and record files | [environment-discovery.md](references/environment-discovery.md) |
| Why a mandatory rule exists | [mandatory-rules-rationale.md](references/mandatory-rules-rationale.md) |
