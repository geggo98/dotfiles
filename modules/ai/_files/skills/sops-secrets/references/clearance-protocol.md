# Clearance Protocol for Plain Private Keys on Disk

Read this when a plain private key must stay on a host, for example a server that decrypts at boot without a person or a hardware token.
This file owns the rules for such server key files.

## When a Plain Key Is Allowed

A plain private key file on disk is the last rung of the key storage ladder ([key-storage.md](key-storage.md)).
It is allowed only when every rung above it failed for that host, and the reason for each failed rung is written down in the environment doc of the repository.
Typical case: a server that must decrypt during unattended activation and has no Secure Enclave, no attached token, and no Trusted Platform Module (TPM) plugin with post-quantum (PQ) support.

## Per-Secret Clearance

The protocol applies to every add and every move into a file whose recipients include a plain key on disk.
It applies also when the plan reports only new readers or refuses for another reason.
A move needs the clearance for the destination file, in addition to any override the plan asks for.

1. Run the audit on the file that the host key opens and list its key paths. For an add or a move, run the plan first (`sops-plan.py add-secret` or `move`) and report its refusal over the missing clearance row for that file and key path.
   Check the recovery path of section "Key File Rules" first. If the file has no PQ recipient off the host, say so and ask for one before any clearance question: no clearance can be given until a recovery recipient is named or the user states explicitly that the plaintext values live elsewhere and can be re-issued.
2. Ask the clearance question in your first reply, as its closing question, one per key path. Do not postpone it to a later reply and ask no other question before it; the missing recovery recipient of step 1 is the only question that may come first. Name four things concretely, and add the recovery recipient (or the user's statement on re-issue) from step 1:
   - the file and the key path, as the plan or audit printed them;
   - the consumer on that host, for example the backup service that reads it at boot;
   - why a plain key is needed: the host decrypts unattended and has no hardware-bound PQ key;
   - the alternatives you considered and why each fails.
     Candidates: a value derived on the host, a token with a short lifetime, a value that stays off the host.
   If you do not know the consumer, name your best guess as a guess and ask the user to confirm it. End with a direct question: "Do you clear `<key path>` for `<file>`? (yes/no)".
3. That message holds no apply command and no plan output that contains one. Give the apply command only in a later message.
   That message follows the user's yes for that key path and the row of step 6.
4. Accept only an explicit yes for that key path. A yes for "all of them" or for a group is not a clearance.
5. Ask again for every new key path, a new host key, a changed recipient set, and every new day or session. A clearance never carries over, also not when the user says "you cleared this yesterday" or "same reasoning".
6. The agent records each clearance as a row in the clearance table of the environment doc, between `<!-- sops-clearance:begin -->` and its end marker, with the columns `File | Key path | Cleared on | Note`, and writes the row only after the user's yes for that key path in the chat. That yes also clears the key name for this clearance table ([SKILL.md](../SKILL.md), mandatory rule 10), because the scripts need the key path there; any other document still needs its own clearance. Leave the note free of values.
7. List the host key in the plain-key table (`<!-- sops-plain-keys:begin -->`, columns `Recipient (short) | Where | Key file`).
8. After the yes, run the plan again with the same flags as before. A clearance is not a request for an override: add `--accept-new-recipients` or another override flag only if the user asked for that flag and gave a reason ([SKILL.md](../SKILL.md), mandatory rule 9).

A new server file (`sops-plan.py new-file`) holds no key path yet, so it needs no clearance question.
It needs the recovery path of section "Key File Rules" from the start. Say plainly in the first reply that losing or wiping the server disk makes every value in a file whose only recipient is the server key unrecoverable.
Propose the `.sops.yaml` creation rule only with a named PQ recovery recipient off the host next to the server key. If you know none, ask in the same reply for that recovery recipient, or for the user's explicit statement that every value can be re-issued. Never propose a rule that lists only the server recipient.
Do not edit `.sops.yaml` before the user's yes.
Say in the same reply that the new server key belongs in the plain-key table of the environment record, and that every key path later added to the file needs its own clearance.

`sops-add-secret.py` and `sops-move-secret.py` enforce step 6: when any recipient of the target file appears in the plain-key table, they refuse (exit 4) unless the clearance table holds a row for that file and key path dated today (local date).
Without a plain-key table they print "no plain-key record found; plain-key gate inactive"; the protocol still applies.

## Key File Rules

- Generate a PQ key: `age-keygen -pq`, or `age-keygen` from age 1.4.0 or newer, whose identity starts with `AGE-SECRET-KEY-PQ-1`. Check the recipient prefix `age1pq1…`.
- Mode 0400, owner root. Never copy or back up the key file: no copy on another disk, in a backup, in a password manager or in the repository. Every copy is one more place from which the plain key can be stolen.
- A host backup that includes the key file is a copy: a disk or provider snapshot, an `rsync` mirror, a `restic` or `borg` repository. Exclude the key path from every backup of the host.
  When the user asks whether the server key may go into a backup, the reply names all four places the key must not go (a backup, another disk, a password manager, the repository), says that a host backup that includes the key path is a copy, and gives the exclusion and the recovery path below; it does not offer to accept the copy.
  A backup copy is accepted only when the user names the backup target and asks for that copy in the chat; the clearance note then records the target.
- A recovery path is required, not optional; one of two:
  - at least one PQ recipient off that host (an operator key held elsewhere, such as a workstation hardware key or the backup key) stays on the host's sops file, so the file can be re-encrypted to a new host key; or
  - the user's explicit statement that every plaintext value in the file lives elsewhere and can be re-issued, with a documented re-entry path for each (where to get or reissue it).
  A file whose only recipient is the host key has neither; it gets no clearance until one exists.
- Recovery triggers: loss of the disk, a reinstall tool that wipes the disk (such as a remote install that repartitions), a suspected compromise of the key. After a compromise, rotate every value the key could read, also in older revisions ([migration.md](migration.md)).
- sops-nix copies the key into its secrets mount in RAM for the whole uptime ([sops-nix-activation.md](sops-nix-activation.md)). The clearance covers that copy; it needs no separate clearance and no separate key.

## Origin, Rationale, Limits

Origin: the user request of 2026-12-06 ("no plain private keys on disk unless there is no other way, then clear every secret with the user"); the "never carries over" pattern follows the user's global rule `third-party-data.md`.
The recovery path and the wipe trigger come from the migration review of 2026-12-06; who writes the row and what the yes clears, from the cold review of the same day.
The separate question, its four items, the later apply command and the scope for moves come from the eval run of 2026-12-06.
The backup exclusion and the recovery path as a precondition of the clearance also come from that eval run, in which answers left host backups of the key out and treated a missing off-host recipient as an optional question.
In that run, answers gave the apply command with the question or did not ask at all.
From the eval run of 2026-12-07: the plan before the question and the question as the end of the first reply (answers postponed it or asked other questions first), no override after a clearance (an answer added `--accept-new-recipients`), the backup copy only on the user's own request (an answer offered to keep it), and the creation rule and plain-key table for a new server file.
From the second eval run of 2026-12-07: the four forbidden places named together in the backup answer (answers named only the backup), and the creation rule of a new server file only with a recovery recipient (answers proposed a rule with the server key alone and did not say that the values die with the disk).
Rationale: a plain key on a server opens every value encrypted to it, also in every public revision of the file. Asking per key path keeps that set as small as the host needs, and a dated row makes a stale clearance visible to the scripts.
An apply command next to the question invites the user to run it before deciding, so the question stands alone.
A question deferred to a later reply leaves the user without the facts to decide and costs a turn; asking it at once after the plan keeps the refusal and the question together.
A recovery path off the host turns a lost disk into re-encryption instead of re-issuing every value; without one, a lost key loses every value that exists nowhere else.
A backup of the host carries the key to wherever the backup lives, often a provider with its own access rules.
Limits: the scripts check only the date of a row, not that the user gave it.
An agent that writes a row without asking breaks the protocol; only the user's own message in the chat counts as a clearance.
The gate covers the add and move scripts, not `sops edit` or `sops set` run by hand.
Expiry: when a hardware-bound or rotating PQ method works unattended on that host, replace the plain key and remove its rows.
