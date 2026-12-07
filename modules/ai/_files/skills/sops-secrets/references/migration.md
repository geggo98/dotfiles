# Migration to Post-Quantum Recipients

Read this when you decide which secrets need rotation, keep the ledger, plan the order of a migration, or check whether a tool is ready.
PQ means post-quantum. This file owns the ledger, the rotation order and the watch list. What an exposed key path and the flag `data-key-exposed` mean: [recipient-classes.md](recipient-classes.md).

## Phases

Each phase starts only when its entry gate holds and ends with its check.
The column "Actor" says who does the work. "Agent" means the agent may run it. "User" means the user runs it in their own terminal; the agent only prints the exact command and never runs it.
Every test decryption in the exit checks uses the recipe in [leak-safety.md](leak-safety.md), section "Test Decryption".

| Phase | Work | Actor | Entry gate | Exit check |
|---|---|---|---|---|
| 0 Inventory | `sops-audit.py --history` over remote branches, tags and `HEAD`; note every exposed key path | agent | none | the audit names the refs it scanned and more than 0 files |
| 1 Readiness | throwaway end-to-end test of every tool the next phases use, including the Secure Enclave readiness test ([key-storage.md](key-storage.md)), with one throwaway identity per identity kind planned for phase 2 | user; the agent prints the commands and may run plans and the audit on the throwaway files | the watch-list items for the operations of phases 2 to 5 are safe | each throwaway file decrypts with each throwaway identity alone |
| 2 New identities | one PQ identity per device, plus the backup identity | user (key generation on each device); the agent prints the commands | phase 1 | each new identity alone test-decrypts a throwaway file |
| 3 Add PQ recipients | add each new recipient to the rules, and per file the plan and apply of `sops-add-recipient.py` (runs `updatekeys`); no rotate yet and no new value: the rotate follows the last recipient change, in phase 4 (section "Carried-Over Data Key") | agent: rule change after the user's yes, and the plan ([operations.md](operations.md), section "sops-add-recipient.py"); user: `--apply` | phase 2 | every machine decrypts each file with only its new identity; the audit still says weak (the mix is weak) |
| 4 Remove classical recipients | remove them from the rules; per file, from the repository root, `sops --config <repo root>/.sops.yaml updatekeys -y FILE`, then `sops --config <repo root>/.sops.yaml rotate -i FILE` BEFORE any new value enters it; then the commit | agent: rule change after the user's yes, and the audit; user: both sops commands, which the agent prints, and the commit (agents never commit) | phase 3 | audit at `HEAD`: every file pq-hybrid, no flag `data-key-exposed` |
| 5 Remove plain keys | delete classical key files, also from the default locations sops and sops-nix search; re-test activation | user; the agent runs `sops-audit.py --hygiene` | phase 4 committed | `sops-audit.py --hygiene` shows no classical key; activation works |
| 6 Rotate values | per exposed key path: issue a new value at its issuer, revoke the old one, store it, add a ledger row | user: issuer, and `sops-add-secret.py … --replace --apply`; agent: the plan, the audit, and the ledger row after the user's clearance of the key name | phase 4 for that file | the audit lists no open exposed key path |
| 7 Server keys | follow [clearance-protocol.md](clearance-protocol.md); move to a hardware-bound or rotating PQ method once one is reliable | agent asks per key path; user answers and changes the server | phase 4 for the server file | clearance rows exist for every key path in the server file |

No script of this skill removes a recipient, so phase 4 uses two sops commands directly.
Print them in the form of [operations.md](operations.md), section "Commands for the User": run from the repository root, with `--config` before the subcommand.
A bare `sops updatekeys -y FILE` takes the rules of the first `.sops.yaml` in the current directory or its parents and can remove a recipient ([sops-cli-facts.md](sops-cli-facts.md), section "Flags and Config Lookup").
The commands make no backup: before them, the file must be committed and unchanged, so that git holds the old state.

Phase 4 runs `rotate -i` before new values because `updatekeys` keeps the data key.
Without the rotation, a new value would be encrypted under a data key that older public revisions wrap for classical recipients. `sops-add-secret.py` refuses that case (exit 4).

Neither `updatekeys` nor `sops rotate` nor any other re-encryption ends the exposure of values that were readable in older public revisions; only a new value from its issuer does (phase 6).

### Carried-Over Data Key

When the audit flags a file `data-key-exposed`, its data key carried over from an earlier weak recipient set.
Then the rotate command, run by the user in their own terminal, comes after the last recipient change and before any new value; if no recipient change is due, it is the first step. The agent plans again after the rotate and only then adds values.
A recipient change before the rotate is safe: the rotate replaces the data key that `updatekeys` passed on. Every plan made before the rotate reports the file as weak.
The reason: the classical recipient of an older revision unwraps the same data key as the new PQ recipient. A new value written under that data key and pushed is readable with the old classical key, although the file now lists only PQ recipients. So rotate the data key first, then write new values.

## Ledger

The ledger is a table in an environment doc of the repository, between `<!-- sops-ledger:begin -->` and its end marker, with the columns `File | Key path | Rotated in commit | Date | Note`.
The audit finds it by the marker; `--ledger FILE` overrides the search. Without a ledger, the audit treats every exposed key path as open.

A key path counts as **rotated** when all three hold:

1. a new value was issued at its issuer and the old one revoked;
2. the new value was written in the commit named in the row;
3. that commit's revision of the file is pq-hybrid and not flagged `data-key-exposed`.

The audit checks 2 and 3 against git history; 1 is the user's statement. A row whose commit fails check 3 stays open.
The note holds no value, no value length and no hash. Key names enter the ledger only with the user's clearance ([SKILL.md](../SKILL.md), mandatory rule 10).

## Rewriting History Does Not End Exposure

GitHub's guide on removing sensitive data says: "If the sensitive data is a secret, such as a password, token, or credential, first revoke or rotate the secret."
After a rewrite and force push, the commits "may still be accessible elsewhere".
The guide names clones and forks, access "directly via their commit hashes in cached views on GitHub", and pull requests that reference the commits (<https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository>, read 2026-12-06).
So a history rewrite does not reduce what an attacker who harvested the repository can decrypt later. Only rotating the value at its issuer does. How long GitHub keeps unreachable commits: unconfirmed.

## Watch List

Check each item before the phase that needs the blocked operation. "Blocks" names the operation that is unsafe or impossible until the item is safe.

| Item | Blocks | Safe when | How to check |
|---|---|---|---|
| sops with native tag recipients and age >= 1.4.0 in sops | nothing today; encrypt to `age1tagpq1…` works through `age-plugin-tagpq` on `PATH` | a sops release lists it | sops release notes; sops issue #2129 |
| sops-nix re-vendoring sops and age | nothing known; the identity plugin handles v2 tag stanzas | nothing to wait for | sops-nix changelog; a throwaway activation test |
| age-plugin-se >= 0.3.0 (0.2.0 and 0.2.1 returned a non-PQ recipient from `recipients --pq`), on macOS 26, built with Swift 6.2 or newer (an older build fails with `pqUnsupported`) | decrypt and activation with Secure Enclave PQ keys | the readiness test passes ([key-storage.md](key-storage.md)) | `age-plugin-se --version`; `keygen --pq` on a throwaway key prints a recipient that starts with `age1tagpq1` and no "not supported" message |
| age-plugin-yubikey >= 0.6.0 (normal release of 2026-12-03, not a beta: only the P-256 half in hardware, ML-KEM seed extractable, PIN-sealed unless the PIN policy is `never`) | the YubiKey backup identity | the version is in your package set | `age-plugin-yubikey --version` |
| age-plugin-yubikey 0.6.0 decrypts v1 `mlkem768p256tag` stanzas written by `age-plugin-tagpq` from age 1.3.x | decrypt of files encrypted before age 1.4.0 with a YubiKey identity | a throwaway test passes (unconfirmed) | encrypt a throwaway file with the age 1.3.x plugin, decrypt with the YubiKey |
| age >= 1.4.0 in the nixpkgs that sops-nix uses | nothing; it changes what `generateKey` produces (PQ instead of X25519) | nothing to wait for | `age --version` in that package set; prefix of a generated key |
| hardware PQ tokens out of beta (for example Yubico's PQC beta program: early access opened 2026-11-03, application needed, "not production use"; still beta per Yubico's "PQC Beta Program" page, checked 2026-12-07) | a token that holds the ML-KEM half in hardware | the vendor calls it production-ready | vendor pages |
| password manager with PQ encryption at rest (for example 1Password: RSA-OAEP 2048 vault wrapping on 2026-12-06) | storing an identity there as PQ-safe | the vendor documents a PQ wrapping of vault keys | vendor white paper |
| TPM plugin with PQ | unattended PQ decryption on servers with a TPM | a released plugin supports ML-KEM | plugin release notes |
| fail-closed PQ-only switch in sops | enforcement inside sops; until then the audit enforces | a sops release has one | sops release notes; rage has `AGE_PQC_REQUIRED` since 0.13.0 |
| your repository's dependency update policy | any tool upgrade above | the new version passed the policy (for example a cooldown) | the repository's update docs |

### Dated Facts: Recheck Before You Rely

Rule: a statement of fact about a new or beta product carries the date it was checked.
It also tells the reader to recheck the matching watch-list row before relying on it or deciding.
This covers PQ support in the Secure Enclave, in YubiKeys and in password managers such as 1Password.
It also covers the age, sops and plugin versions in nixpkgs, and sops-nix support.
An answer to "can X do PQ" has three parts and never a bare yes or no:

1. The finding with its date. Example: "As of 2026-12-06, 1Password wraps vault keys with RSA-OAEP 2048."
2. What would change it, from the column "Safe when". Example: "a white paper with a PQ wrapping of vault keys".
3. Where to recheck: the row and its column "How to check". Example: "row 'password manager …': the vendor white paper".

Origin: evals of 2026-12-06. Answers about the YubiKey beta and 1Password PQ gave dates or a fixed "no", but no recheck.
Rationale: these products changed within days of the check (age-plugin-se 0.3.0 on 2026-12-01, age-plugin-yubikey 0.6.0 on 2026-12-03).
A bare "no" read in 2027 can be wrong and block a sound choice; a bare "yes" can let a classical key pass as PQ.
Limits: settled facts need no recheck note, such as the weakest-link rule or the sops behaviour in [sops-cli-facts.md](sops-cli-facts.md).
If no watch-list row matches, name the source and its date instead and suggest a new row.

## Rotation Order

Give the order as a list of named key paths, not as a general statement.
Run `sops-audit.py --history` yourself: it reads only the plaintext metadata and decrypts nothing, so it is the agent's step (phase 0), not the user's.
From its output, list each exposed key path by file and key path, and propose a rotation order for exactly those paths with the rules below, one reason per path.
An answer that only tells the user to run the audit names no path and does not count as a rotation order.
Key names are not secrets, but they enter the ledger only with the user's clearance ([SKILL.md](../SKILL.md), mandatory rule 10).

Rotate values in this order:

1. A value that was pasted into the conversation or leaked in any other way comes first. The user rotates it at its issuer and revokes the old one before any new value goes into the file ([leak-safety.md](leak-safety.md), section "Incident: a Value Reached the Context").
2. Values whose file revisions with a non-PQ verdict or the flag `data-key-exposed` are in public history, earliest first-exposure first.
3. Within that, low-entropy values first (passwords, PINs, short tokens). A broken recipient opens every value alike, but a low-entropy value has two more ways out: it is often reused or guessable elsewhere, and a MAC-mismatch line that reached a log or an issue lets an attacker test guesses offline without any key ([leak-safety.md](leak-safety.md), section "Error Texts").
4. Then by impact: what the value opens and for how long.
5. Where the issuer allows two live credentials, issue the new one, switch the consumer, then revoke the old one. Otherwise revoke and replace in one window.

## Origin, Rationale, Limits

Origin: the user request of 2026-12-06: use the skill in early 2027 to move recipients to PQ hybrid, rotate sops keys, remove keys from disk, and rotate step by step every secret that old keys encrypted in git.
The data-key exposure, the order in phase 4 and the blocks of the watch list come from the migration review of 2026-12-06; the actor column and the test-decryption recipe from the cold review of the same day.
The rotation before any new value for a carried-over data key (after the last recipient change, as decided in the review of 2026-12-07), the sentence on re-encryption and exposure, and the explicit `--config` come from the eval run and the review of 2026-12-06: an answer had said that rotating the data key ends the exposure, another started a value task with adding recipients instead of the rotate, and bare commands could pick up the wrong `.sops.yaml`.
The carry-over reason in "Carried-Over Data Key", the named key paths in "Rotation Order" and the dated beta and build facts of the watch list come from the eval review of 2026-12-07: answers gave the rotation order only in general, did not say why a new value under a carried data key leaks, and left out the beta date and the Swift build condition.
The audit as the agent's own step and the pasted value first in "Rotation Order" come from the second eval review of 2026-12-07: answers told the user to run the audit instead of naming the exposed paths, and put a pasted value behind the history order.
Facts: Yubico's beta from <https://www.yubico.com/pqc-beta-program/> (checked 2026-12-07); sops `updatekeys` and `rotate` measured on sops 3.13.3, 2026-12-06 ([sops-cli-facts.md](sops-cli-facts.md)); rage `AGE_PQC_REQUIRED` from the rage v0.13.0 release notes (<https://github.com/str4d/rage/releases/tag/v0.13.0>, read 2026-12-06); the tool versions from their release pages (<https://github.com/remko/age-plugin-se/releases/tag/v0.3.0>, <https://github.com/str4d/age-plugin-yubikey/releases/tag/v0.6.0>, <https://github.com/FiloSottile/age/releases/tag/v1.4.0>, read 2026-12-06).
Rationale: a harvest-now-decrypt-later attacker keeps every public revision. Re-encrypting protects only future revisions; a new value at the issuer makes the old ciphertext worthless. The gates keep each phase from relying on a tool that is not ready.
Limits: the ledger trusts the user's statement that the old value was revoked. The audit sees only the refs it scanned; forks and clones outside them are unknown. Watch-list states change; recheck them on the day of each phase instead of trusting this file.
Expiry: when every file is pq-hybrid without the flag `data-key-exposed` and the ledger has no open row, phases 0 to 6 are done; the watch list stays.
