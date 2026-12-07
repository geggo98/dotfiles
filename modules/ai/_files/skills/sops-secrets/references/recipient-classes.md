# Recipient Classes, Verdicts and History Exposure

This file says how the audit classifies a sops recipient and judges a file.
It also says what a non-post-quantum (non-PQ) revision in the git history means.
Scripts and flags: [operations.md](operations.md). Ledger and rotation order: [migration.md](migration.md).

## 1. Threat Model

All elliptic curves of 256 bit (X25519, Ed25519, P-256) count as broken.
RSA and larger curves fall to the same quantum algorithm (Shor), only later; they are an interim class, not post-quantum (PQ).
Confidentiality must therefore rest on ML-KEM (FIPS 203); in a hybrid recipient only the ML-KEM part counts.
An attacker can copy ciphertext today and decrypt it later ("harvest now, decrypt later"), so every committed revision of a public repository is already harvested.
The audit therefore judges every revision, not only the working tree.

### Tiers at a Glance

Each file gets the tier of its weakest recipient (several key groups: section 4). Only `pq-hybrid` without a flag passes.

| Tier or flag | Example |
|---|---|
| `pq-hybrid` | `age1pq1…`, `age1tagpq1…` |
| `interim` (not PQ) | `ssh-rsa AAAA…` with 4096 bit, PGP RSA-4096 or P-384 |
| `weak` | `age1…` (X25519), `ssh-ed25519 AAAA…`, `age1tag1…`, `age1se1…`, RSA below 4096 |
| `unknown` | an unclassified plugin, PGP without its key in the keyring |
| flag `auth-dependent` | cloud KMS, Vault transit: as strong as the login path |
| flag `mixed` | PQ and non-PQ recipients in the deciding group; never passes (section 5) |
| flag `data-key-exposed` | PQ recipients, but an older revision wrapped the data key for weak ones; tier then `weak` (section 6) |

Origin: the user's decision of 2026-12-06, recorded in the session brief; the order of the tiers is that decision (all 256-bit elliptic curves count as broken). The table moved here from SKILL.md on 2026-12-06.
Rationale: the decision fixes the order of the tiers below; without it "strong" has no meaning.
Limits: the model is an assumption, not a forecast. age's own page counts SSH recipients, RSA included, as not PQ (<https://age-encryption.org/pq-warning>, read 2026-12-06); the tier `interim` exists only because the user accepts RSA-4096 and curves above 256 bit for a transition.

## 2. Classification by Recipient Form

| Form (truncated) | How the audit recognises it | Expected stanza | Tier or flag | Note |
|---|---|---|---|---|
| `age1…` | `age1`, no second `1` in the string | `X25519` | weak | sops parses it natively |
| `age1pq1…` | prefix `age1pq1` | `mlkem768x25519` | pq-hybrid | ML-KEM-768 + X25519; sops >= 3.12.1 |
| `age1tagpq1…` | prefix `age1tagpq1` | `mlkem768p256tag`, `mlkem768p256tagv2` | pq-hybrid | ML-KEM-768 + P-256; Secure Enclave or YubiKey plugin |
| `age1tag1…` | prefix `age1tag1` | `p256tag`, `p256tagv2` | weak | P-256 only |
| `age1se1…` | prefix `age1se1` | `piv-p256` | weak | the classic Secure Enclave type |
| `age1yubikey1…` | prefix `age1yubikey1` | `piv-p256` | weak | the classic YubiKey type |
| other plugin `age1<name>1…` | second `1` after a plugin name | any | unknown | the stanza cross-check may lower it further, never raise it |
| `ssh-ed25519 AAAA…` | SSH type name | `ssh-ed25519` | weak | age converts it to X25519 |
| `ssh-rsa AAAA…` | modulus length read from the public blob | `ssh-rsa` | interim at >= 4096 bit, else weak | measured: a 4096-bit and a 2048-bit blob told apart without decrypting |
| `ecdsa-sha2-nistp384 AAAA…` | none | none | rejected by sops | sops 3.13.3: "failed to parse input, unknown recipient type"; use PGP or KMS |
| PGP fingerprint | algorithm of the PKESK packet in `enc`, key size from the local keyring | none | RSA >= 4096 or ECDH above 256 bit: interim; RSA below 4096, ElGamal, ECDH on a 256-bit curve: weak; ML-KEM subkey: pq-hybrid; not in the keyring: unknown | the sops file stores only the fingerprint |
| AWS KMS, GCP KMS, Azure Key Vault, Vault transit, HuaweiCloud KMS | the metadata list it sits in | none | flag `auth-dependent`, no tier | the wrapped key is symmetric; the login path decides |

PGP algorithm ids read from the PKESK packet: 1, 2 and 3 are RSA, 16 is ElGamal, 18 is ECDH, where the curve decides (RFC 9580, <https://www.rfc-editor.org/rfc/rfc9580>).
The ids of PQ algorithms (draft-ietf-openpgp-pqc, LibrePGP Kyber in GnuPG 2.5) are unconfirmed; such a key shows as `unknown`.

For a symmetric service the audit reports the authentication path as "unknown" unless the user states it.

**Curves above 256 bit reach sops by two routes only.** P-384, P-521 and X448/Ed448 have no age recipient form, and sops rejects P-384 SSH keys. Such a key enters sops only as a PGP key (an ECDH subkey on that curve, tier `interim`) or behind a cloud KMS (flag `auth-dependent`; the curve then protects only the login path).

Origin: recipient forms from the sops 3.13.3 source (function `parseRecipient` in <https://github.com/getsops/sops/blob/v3.13.3/age/keysource.go>, read 2026-12-06) and from runs of sops 3.13.3 on throwaway keys on 2026-12-06; the tiers from the threat model in section 1.
Rationale: the recipient string is public in every sops file, so the audit can classify it without any key.
Limits: the layouts of the KMS and Vault lists come from the source only and were not produced in a run. A PGP key that is not in the local keyring cannot be judged.

## 3. Stanza Cross-Check

Each `enc` block of an age recipient is a small age file with a public header.
The audit reads the stanza type from the `-> TYPE` lines of that header and compares it with the class of the recipient string.

- Stanza classes come from <https://github.com/FiloSottile/age/blob/v1.4.0/internal/inspect/inspect.go> (read 2026-12-06): `X25519`, `ssh-ed25519`, `p256tag`, `p256tagv2`, `piv-p256`, `tpm-ecc`, `tlock` and `ledger-k256` are weak; `mlkem768x25519`, `mlkem768p256tag`, `mlkem768p256tagv2` and `sntrup761x25519` are pq-hybrid; `ssh-rsa` takes the size of the recipient string; `gpg-v1` and `resign-pkesk-v1` are unknown.
- `scrypt`, `fido` and `age-encryption.org/fido2prf` carry age's `postquantum` label but are not expected in a sops file; the audit reports them as a note.
- A type ending in `-grease` is ignored. The source says: "Types ending in "-grease" are ignored. They are random stanzas that rage adds to exercise the handling of unrecognized recipient types."
- sops writes one age file per recipient, so each `enc` block must hold exactly one stanza that is not grease. More than one, or a type that the table does not name, gives `unknown`.
- The recipient takes the weaker of the string class and the stanza class.

What the check catches: a plugin that nobody has classified yet, and a recipient string that does not match its stanza.
What it does not fix: the age-plugin-se 0.2.x defect. Its release notes for v0.3.0 say that in v0.2.0 and v0.2.1 "`recipients --pq` returned a non-post-quantum recipient", and that "Recipients starting with `age1tagpq1` were not affected" (<https://github.com/remko/age-plugin-se/releases/tag/v0.3.0>, read 2026-12-06). The string check already catches such a recipient. The `piv-p256` stanza of that defect appeared only with `age -e -i`, which sops never runs.

Origin: review finding of 2026-12-06 on the first stanza check.
Rationale: defence in depth; the string check alone trusts the plugin name.
Limits: the stanza table is that of age v1.4.0; a newer age can add types, which then show as `unknown` until the script learns them.

## 4. Weakest Link and Key Groups

sops wraps the one data key of a file once for every recipient.
Within a key group, any one recipient alone recovers the group's share.
With key groups, an attacker needs `shamir_threshold` groups.

The file verdict:

1. Give each group the tier of its weakest recipient.
2. Sort the group tiers from weak to strong.
3. The file tier is the element at position `threshold - 1` (counted from 0).

A file without `key_groups` is one group with threshold 1, so its tier is that of its weakest recipient.
If `shamir_threshold` is missing and there are several groups, sops uses the number of groups.

Example 1: groups `[R1]` and `[R2, PQ]`, threshold 2, R1 and R2 weak.
The group tiers are weak and weak; position 1 is weak. The file is weak: R1 and R2 together open it.

Example 2: groups `[R1]` and `[PQ]`, threshold 2.
The group tiers are weak and pq-hybrid; position 1 is pq-hybrid. The attacker needs the PQ group, so the file is pq-hybrid.

A flag (`auth-dependent`) is carried to the file when the recipient that decides holds it. A group of only symmetric recipients has no tier and the flag.

Origin: measured with sops 3.13.3 on throwaway keys on 2026-12-06 (groups `[R1]`, `[R2, PQ]`: each key alone failed, R1 with PQ succeeded, R2 with PQ in the same group failed); the formula is the design correction of the same day.
Rationale: a PQ recipient next to a weak one in the same group protects nothing, because the attacker uses the weak one.
Limits: only threshold equal to the group count and 2 of 3 were run; other thresholds follow from Shamir's scheme and were not measured.

## 5. Mixed Recipients

sops accepts a PQ and a classical recipient in one file, and either key alone decrypts it.
The `age` command refuses the same mix: "incompatible recipients: can't mix post-quantum and classic recipients, or the file would be vulnerable to quantum computers".
sops does not inherit this check, so the audit enforces it.
A key group is mixed when it holds PQ and non-PQ recipients.
The deciding group is a group whose tier equals the file tier of section 4.
A mixed group decides the file tier when it is a deciding group.
Then the file keeps that tier, the tier of the group's weakest recipient, and gets the flag `mixed`.
A file with this flag never passes the audit.
Example: one group with `age1pq1…` and RSA-4096 is `interim [mixed]`.
A mixed group that does not decide gets no flag. Example: groups `[R1, PQ]` and `[PQ]` with threshold 2 are `pq-hybrid` without a flag, because the attacker must still break the second group.
Example 2 of section 4 (groups `[R1]` and `[PQ]`) has no mixed group and passes.

Origin: run of sops 3.13.3 and age 1.3.2 on throwaway keys, 2026-12-06.
The per-group rule comes from the consistency review of the same day: the audit had flagged a correct file of section 4, Example 2.
Rationale: without the audit, nothing stops one classical recipient from voiding a PQ one.
A flag on a group that does not decide would fail a correctly built file.
Limits: when several groups share the file tier, a mixed one among them sets the flag, because the attacker can break any of them.

## 6. History Exposure and the Data Key

A classical recipient of an older revision unwraps the same data key as the new PQ recipient, as long as no `rotate` ran in between. So a new value written under that data key and pushed is readable with the old classical key. Rotate the data key first, then write new values.

A revision with a non-PQ verdict exposes every key path present in it: a future attacker unwraps the data key through the weak recipient and reads every value of that revision.

`updatekeys` re-wraps the same data key for the new recipient list and changes no value; `rotate` makes a new data key and re-encrypts every value.
So a file that turned PQ through `updatekeys` alone still has the data key that older public revisions wrapped for weak recipients.
The audit checks this for each pair of a non-PQ or `data-key-exposed` revision and its direct successor of the same path:

| Outcome | Evidence | Meaning |
|---|---|---|
| carried | some `ENC[...]` string (the `sops.mac` value included) is identical in both revisions | same data key: the successor's data key is exposed |
| rotated | no identical string, and a value present in both has the same `iv` but different `data` | `rotate` ran: new data key |
| undeterminable | neither | treated as exposed, with a note (fail closed) |

An equal `iv` alone never proves a carried data key.

**The term.** The audit prints the flag `data-key-exposed` for a file whose data key is exposed in this sense, and then gives that file the tier `weak`, also when all its recipients are PQ hybrid.
The plan of `sops-add-secret.py` prints the same state as the label "pq-recipients, data key exposed (counts as weak)"; the plan of `sops-move-secret.py` prints "data key …, exposed" after the verdict of the source and the destination file.
Such a file or revision counts as weak for every gate and for the ledger. The other files of this skill use only the flag name `data-key-exposed`.

Who can read what:

- A recipient added by `updatekeys` can read every committed revision since the last `rotate`.
- A removed recipient keeps reading every revision it could read before.
- Neither `updatekeys` nor `sops rotate` nor any other re-encryption ends the exposure of values that were readable in older public revisions; only a new value from its issuer does. Revoke the old value too ([migration.md](migration.md), section "Ledger").
- If the audit flags `data-key-exposed`, the user runs the rotate command of [operations.md](operations.md), section "Commands for the User", on that file. The rotate comes after the last recipient change and before any new value; if no recipient change is due, it comes first. The agent plans again after the rotate ([migration.md](migration.md), section "Carried-Over Data Key"). The rotation protects only what is written after it.

Outside a git repository the audit reports "no history" and judges the recipients only.

Origin: measured with sops 3.13.3 on throwaway keys on 2026-12-06: `updatekeys` left values, `mac` and `lastmodified` unchanged; `rotate` changed every `data` and `tag` and kept every `iv`. The three outcomes are the design decision of the same day.
The sentence on re-encryption and exposure and the rotation first for a flagged file come from the eval run of 2026-12-06, in which an answer said that rotating the data key ends the exposure of old revisions. The review of 2026-12-07 fixed the place of the rotate after the last recipient change, the same order as [operations.md](operations.md) and [migration.md](migration.md). The second eval review of 2026-12-07 put the reason first, because answers left it out.
Rationale: a `data-key-exposed` file makes the new PQ recipients worthless for every value written later under that key.
Limits: that `set` reuses the data key is inferred, not measured. The rule "equal iv, different data means rotated" rests on the observed behaviour of sops 3.13.3; the source reason is unconfirmed.

## 7. Tool Support

Which sops and age versions support which recipient: [sops-cli-facts.md](sops-cli-facts.md), section "Tool Versions" (moved there on 2026-12-07 to keep this file short).

## 8. Unconfirmed

- PQ PGP: the PKESK ids, and sops decrypting with an ML-KEM subkey.
- The authentication path behind each symmetric service.
- That `sops set` reuses the data key of the file.
- Thresholds other than "all groups" and "2 of 3".
