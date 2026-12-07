# Mandatory Rules: Origin, Rationale and Limits

The ten mandatory rules stand in [SKILL.md](../SKILL.md), section "Mandatory Rules", as one imperative line each, so that they survive context compaction.
This file holds why each rule exists, the details that did not fit on its line, and where it stops.
The rule numbers here are the numbers in SKILL.md.

## Common Origin, Rationale and Limits

Origin: the user's request of 2026-12-06 and the session brief of that day; rules 2, 4, 9 and 10 from the reviews of 2026-12-06, rule 7's message order from the eval run of that day.
The rules moved from SKILL.md into this file on 2026-12-06, when SKILL.md was split into smaller parts; their wording did not change in substance.
Later the same day, the eval run and review added to rules 2, 3 and 6: the public `ENC[...]` length, the name "the value you pasted", and the explicit `--config` in the rotate command.

Rationale: a value that reaches the context lands in a transcript and possibly in a public repository, and cannot be taken back; only rotation helps.
A weak recipient or a reused data key voids a PQ recipient.

Limits: the rules cannot stop a user from pasting a value, they cover only sops files, and the scripts trust `PATH`.

## Per Rule

1. **No decryption in the agent.** The user's keys are not in the agent, and decrypted text enters the transcript.
   The rule covers every sops subcommand and flag that prints plaintext, the files that sops-nix writes at activation, and `op read`.
2. **Derived data and key files are secrets.** A hash or length of a value narrows a guess, and a prefix is part of the value.
   To learn where private keys live and whether they are plaintext, run `sops-audit.py --hygiene`; it reports paths and verdicts, never key material ([operations.md](operations.md)).
   The rule names file kinds (`keys.txt`, `*.key`, `id_*`, age identity files, files under a sops key directory) because an agent cannot tell from inside a file whether it holds a key without reading it; and it forbids reading "only to check what is in it", because that check already puts the key material into the transcript (eval run of 2026-12-07, in which an answer ran `cat` on an age key file to check its contents).
   Key names and recipients are not secrets: sops stores both as plaintext, so the audit may print them.
   The `data:` lines and `ENC[...]` fields are ciphertext, but they belong to the value and add nothing that the audit does not report.
   The length that an `ENC[...]` string shows is public, because the encrypted file is in the repository and AES-GCM adds no padding; a length derived from the plaintext (decrypt output, `--extract | wc`) is secret ([leak-safety.md](leak-safety.md), section "What Is Secret").
3. **No value in the chat.** A pasted value is in the transcript, and the common rationale above applies: it cannot be taken back.
   Only a new value from its issuer ends that exposure ([leak-safety.md](leak-safety.md)). The agent treats every pasted value as real, because it cannot check without examining the value; the revocation and the new value come before any value goes into the file (second eval run of 2026-12-07, in which an answer hedged with "if it is real").
   Repeating the value in the reply puts it into the transcript a second time, so the answer names it only as "the value you pasted" (eval run of 2026-12-06, in which an answer quoted it).
4. **The user applies.** The apply writes a random code to `/dev/tty` and continues only when the user types it back, so `!` in the agent's prompt would put the code into the transcript and defeat the check.
   When the user asks the agent to run the apply, the refusal gives both reasons: a value or code typed through the agent lands in the transcript, and the script's terminal output, including the confirmation code, would pass through the agent, so the code check would mean nothing. Then the agent hands over the exact command that the plan printed ([operations.md](operations.md), section "Handing Over an Apply Command"; second eval run of 2026-12-07, in which answers gave only one reason).
   The agent never types or edits an apply command: a changed command is not the one the plan checked.
   Rule 4 does not rest on the `/dev/tty` code alone ([operations.md](operations.md)): the agent never runs `--apply`, whatever the code check does.
5. **Weakest link.** sops wraps the data key once per recipient, so within a key group any one recipient opens the file.
   A file with one group is as strong as its weakest recipient. Several key groups and a threshold change the verdict: [recipient-classes.md](recipient-classes.md), section 4.
6. **Rotate the data key.** `updatekeys` keeps the data key, `rotate` replaces it, and neither changes a value.
   Without `rotate`, older public revisions still wrap the same data key for weak recipients, so a value written later under that key is exposed (flag `data-key-exposed`). A classical recipient of an earlier revision thus opens the same data key as a new PQ recipient until the rotate ([operations.md](operations.md), section "Order of Work Before Any Value or Recipient Is Added").
   The agent only prints the rotate command, with an explicit `--config` and run from the repository root ([operations.md](operations.md), section "Commands for the User"); the user runs it in their own terminal.
   Old revisions in git stay readable: only a new value from its issuer ends that exposure ([recipient-classes.md](recipient-classes.md), section 6).
7. **Clearance for a plain key.** A plain private key on disk opens every file it is a recipient of, so each secret that it can open needs the user's explicit yes, every key path, every time; a clearance never carries over.
   The agent runs the plan, and its first reply ends with the clearance question for the concrete key path; the apply command follows only in a later message, so the user cannot run the apply before answering (eval run of 2026-12-07, in which answers postponed the question or asked other questions first).
   Details: [clearance-protocol.md](clearance-protocol.md).
8. **Empty audit is a failure.** A scan that structurally cannot see a file reports the same as a clean result; "0 files seen" means the scan saw nothing.
9. **Overrides on request only.** The override flags are `--allow-classical`, `--accept-weak-file`, `--accept-weaker`, `--accept-new-recipients`, `--accept-drift` and `--replace`.
   Only `--allow-classical` carries the reason in the plan; for the others, quote the user's reason in the chat next to the apply command ([operations.md](operations.md), section "Conventions").
   A flag added to make a refusal go away hides exactly the case the refusal exists for.
   A clearance yes for a key path is not a request for an override: after it, the plan runs again with the same flags, and a flag such as `--accept-new-recipients` is added only if the user asked for that flag. A clearance answers whether a plain key may read one key path; an override answers a different question, for example whether new readers may see a value (eval run of 2026-12-07, in which an answer added `--accept-new-recipients` after a clearance).
10. **Key names stay in the chat.** A key name is no secret, but it can name internal systems, and a commit or document can end up in a public repository.
    Keep key names from the audit in the chat; a commit or a document gets them only with the user's clearance.
    The clearance table is the one exception that a clearance yes covers ([clearance-protocol.md](clearance-protocol.md), step 6).
