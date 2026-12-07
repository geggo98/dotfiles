---
paths:
  - ".sops.yaml"
  - "**/*.enc.yaml"
  - "**/secrets.nix"
  - "modules/secrets.nix"
  - "modules/nixos-secrets.nix"
---

# SOPS post-quantum migration: key placement, records, watch list

This file holds what is specific to this repository: the move of SOPS (Secrets OPerationS) files to
post-quantum (PQ) hybrid recipients. The general procedure, the tiers and the scripts are in the skill
`sops-secrets` under `modules/ai/_files/skills/sops-secrets/references/`: tiers in `recipient-classes.md`, phases in
`migration.md`, the storage ladder in `key-storage.md`, plain keys in `clearance-protocol.md`. Day-to-day SOPS handling stays in
[secrets.md](secrets.md).

## TL;DR

- Every SOPS file in this repository is **weak** under the threat model of the skill. X25519 and ssh-ed25519
  recipients open each file, and every committed revision had them. All values ever committed count as
  harvestable and need rotation at their issuer.
- Target: each Mac decrypts with a Secure Enclave key (`age-plugin-se keygen --pq`), plus one backup key whose
  medium is still open. The virtual private server (VPS) keeps one PQ key file on disk and only the secrets it needs, each cleared with the
  user.
- Nothing is migrated yet. The tools for the Mac route were released between 2026-12-01 and 2026-12-03 and are
  inside the repository's cooldown. The migration starts in early 2027, when the watch list below allows it.

## Current state (survey of 2026-12-06)

Source: the plaintext `sops:` metadata of each file and the creation rules in `.sops.yaml`; nothing was decrypted.
Counts only; the recipients themselves are in `.sops.yaml` and the files, and this document does not repeat them.

| File | PGP (OpenPGP) | ssh-ed25519 | age X25519 | Verdict |
|---|---|---|---|---|
| `secrets/secrets.enc.yaml` | 1 | 2 | 2 | weak |
| `secrets/infra.enc.yaml` | 1 | 2 | 2 | weak |
| `hosts/FCX19GT9XR/secrets.enc.yaml` | 2 | 1 | 2 | weak |
| `hosts/DKL6GDJ7X1/secrets.enc.yaml` | 1 | 1 | 2 | weak |
| `hosts/p-ion-berlin-xs56r6/secrets.enc.yaml` | 1 | 3 | 3 | weak |

- Every age X25519 recipient is the `ssh-to-age` conversion of an SSH key, not an independent key (computed from
  the public keys with `ssh-to-age` 1.3.0 on 2026-12-06). Every rule carries the `age1…` forms of both Macs' SSH
  keys, so either Mac opens every file. The global rules also list both Macs in ssh-ed25519 form. Each host
  rule lists only its own Mac in that form; hence 1 against 2 in the table. The VPS rule lists both
  Macs and the server's own key in both forms. `.sops.yaml` explains why both forms exist.
- The first PGP recipient of every rule is the recovery key: RSA 4096 primary key with an ElGamal 4096 subkey
  (`gpg --list-keys --with-colons`). Which subkey sops encrypts to is unconfirmed. It is interim at best and does
  not lift any file, because an X25519 recipient alone opens the file.
- No file has a PQ, plugin or key management service (KMS) recipient.
- History: every revision of every file carries classical recipients, back to the first revision of
  `secrets/secrets.enc.yaml` on 2024-01-27.
- Private keys today: each Mac and the VPS hold a passwordless ssh-ed25519 key file (`age.sshKeyPaths` in
  `modules/secrets.nix` and `modules/nixos-secrets.nix`). The PGP recovery key sits in the GnuPG keyring of one
  Mac; its passphrase protection is unconfirmed.

The audit of the skill replaces this table once it runs:
`uv run --frozen modules/ai/_files/skills/sops-secrets/scripts/sops-audit.py --history`.

## Target per host

### Macs (FCX19GT9XR, DKL6GDJ7X1)

- Identity: `age-plugin-se keygen --pq`, recipient `age1tagpq1…`. Both halves stay in the Secure Enclave. The
  plugin needs macOS 26 (facts and sources: skill reference `key-storage.md`, section 2). FCX19GT9XR runs macOS
  26.6.2; the macOS version of DKL6GDJ7X1 is unconfirmed.
- Plugin version: 0.3.0 or later. Versions 0.2.0 and 0.2.1 returned a non-PQ recipient from `recipients --pq`
  (<https://github.com/remko/age-plugin-se/releases/tag/v0.3.0>, read 2026-12-06); nixos-26.11 still ships 0.2.1.
- Class: the Home Manager class of sops-nix (user launchd agent). Decryption from a root daemon with a Secure
  Enclave key is unconfirmed.
- The plain ssh-ed25519 key file leaves the disk in phase 5 of the skill.

### Backup key for the Macs: open decision

A Secure Enclave key dies with its machine, so every file a Mac can open also needs a backup recipient. The user
has not chosen the medium. Options and vendor facts: skill reference `key-storage.md`, sections 2 and 3. What
they mean for the user's two candidates, as of 2026-12-06:

| Candidate | Applies here as | State in this repo |
|---|---|---|
| YubiKey | the plugin route: age-plugin-yubikey 0.6.0, `age1tagpq1…`, PIN policy other than `never`. The user's "PQ YubiKey is beta" holds for Yubico's hardware PQC, not for this route. | nixos-26.11 ships 0.5.1 without hybrid support (watch list) |
| 1Password | not PQ at rest, so only as the store of a passphrase-wrapped `AGE-SECRET-KEY-PQ-1…` file, with the passphrase kept elsewhere | nothing to install |

### VPS (p-ion-berlin-xs56r6)

- Identity: one PQ key file, `age-keygen -pq`, recipient `age1pq1…`, mode 0400, owner root, created on the host,
  never copied, never backed up. No hardware-bound PQ option exists there today (watch list).
- Secrets: only the seven declarations in `hosts/p-ion-berlin-xs56r6/secrets.nix` (WireGuard, read-only backup
  storage, the rclone Dropbox remote). No global or work secret. Each one needs a clearance row below, dated the
  day it is encrypted to the key (skill reference `clearance-protocol.md`).
- Recovery: at least one PQ recipient off the VPS stays on the VPS file, so a Mac can re-encrypt to a new server
  key. Triggers for that: disk loss, key compromise, and a reinstall with `nixos-anywhere`, which wipes the disk
  and with it `/var/lib/sops-nix/` ([ionos-vps.md](ionos-vps.md), "Initial install").
- The clearance also covers the copy of the key that sops-nix keeps in RAM for the whole uptime, and the key is
  made with `age-keygen -pq`, not with `sops.age.generateKey` (both facts: skill reference
  `sops-nix-activation.md`, section 2).

## Records

The scripts of the skill find these tables by their markers. Keep each marker in this file only; a second tracked
Markdown file with the same marker makes the scripts stop with exit 2.

### Plain keys on disk

Empty on purpose. Today the Macs and the VPS hold plain ssh-ed25519 key files (Current state). They stay out of
this table until phase 5 removes them, because listing them would make every add and move need a dated
clearance. Until then the scripts enforce no clearance for any file. Rows are added for the new VPS key, with the
short form the audit prints, when the user confirms it.

<!-- sops-plain-keys:begin -->
| Recipient (short) | Where | Key file |
|---|---|---|
<!-- sops-plain-keys:end -->

### Clearances for secrets under a plain key

A row is valid only on its "Cleared on" date. A clearance never carries over: a new secret, a new key, a changed
set or a new day needs a new answer from the user.

<!-- sops-clearance:begin -->
| File | Key path | Cleared on | Note |
|---|---|---|---|
<!-- sops-clearance:end -->

### Rotation ledger

A row means: new value issued, old value revoked. The new value sits in a revision whose recipients are all PQ
hybrid and whose data key is not exposed. Key names of the work file (`hosts/DKL6GDJ7X1/`) enter this table only after the
user clears them for this public repository.

<!-- sops-ledger:begin -->
| File | Key path | Rotated in commit | Date | Note |
|---|---|---|---|---|
<!-- sops-ledger:end -->

## Watch list (state of 2026-12-06)

The repository's cooldown is 14 days for a hand pin and 5 days for a flake input. nixpkgs channel branches are
exempt, because they advance only to revisions Hydra has built ([updating.md](updating.md), [supply-chain.md](supply-chain.md)).
The flake follows `nixos-26.11`. What each item blocks: skill reference `migration.md`, section "Watch List".

| Item | State in this repo | Ready when |
|---|---|---|
| age-plugin-se 0.3.0 | released 2026-12-01; nixpkgs master since 2026-12-02; backport to release-26.11 merged 2026-12-05; channel still 0.2.1 | in `nixos-26.11`, or a hand pin from 2026-12-15 |
| age-plugin-se PQ build | needs Swift 6.2; the nixpkgs Swift version is unconfirmed | a throwaway `keygen --pq` prints neither "Post-quantum not supported in this build" nor "This OS does not support post-quantum" |
| age 1.4.0 | released 2026-12-01; nixpkgs master since 2026-12-05; backport PR #597918 open | in `nixos-26.11`, or a hand pin from 2026-12-15 |
| age-plugin-yubikey 0.6.0 | released 2026-12-03; backport merged 2026-12-05; channel still 0.5.1 | in `nixos-26.11`, or a hand pin from 2026-12-17 |
| age-plugin-yubikey 0.6.0 reads v1 `mlkem768p256tag` stanzas | unconfirmed | a throwaway file decrypts |
| sops native tag recipients | sops PR #2266 open, issue #2129 open; sops 3.13.3 links age 1.3.1 | a sops release with PR #2266 and age 1.4.0 |
| sops-nix | lock `d5abe5e` (2026-11-23), master `d797e27` (2026-12-03); both vendor sops 3.13.3 | re-check after a sops release |
| Better VPS method with key rotation (blocks the upgrade of the VPS key) | none reliable: no KMS and no documented virtual TPM at the hoster IONOS; the Confidential VM (AMD SEV-SNP, Frankfurt only) is user-operated; push deployment to tmpfs keeps the key off the VPS but needs a manual push after every reboot; age-plugin-tpm 1.0.1 has no PQ | a hardware-bound PQ key or a rotating key service the VPS can use unattended |
| Hardware PQ tokens, 1Password PQ at rest (block the backup decision) | beta (Yubico), not announced (1Password) | a production release or a vendor statement |

Sources: <https://github.com/getsops/sops/pull/2266>, <https://github.com/getsops/sops/issues/2129>,
`gh pr view -R NixOS/nixpkgs` for the merge dates, the sops-nix `go.mod` at both revisions, and the IONOS Cloud
documentation index, all read 2026-12-06.

## Schedule: early 2027

The phases are those of the skill reference `migration.md`. In this repository:

1. Phase 0, inventory: run the audit with `--history` and fill the ledger plan (any time now; read-only).
2. Phases 1 and 2, readiness and new identities: start once age-plugin-se 0.3.0 and a PQ build are in the flake.
   By hand pin, that is 2026-12-15 at the earliest. Create a Secure Enclave key on each Mac and the backup key after the user's
   decision. Test each one alone on a throwaway file.
3. Phases 3 and 4, recipients: add the PQ recipients to every rule. Verify that each Mac decrypts with only its
   new identity. Remove the classical recipients, the PGP recovery key too (RSA and ElGamal are not PQ). Run
   `sops updatekeys`, then `sops rotate -i` before any new value enters a file. Exception, the VPS rule: keep the
   server's ssh-ed25519 and `age1…` recipients until step 6. Once the VPS decrypts with its `age1pq1…` key,
   remove them and run `sops rotate -i` on that file.
4. Phase 5: remove the ssh-ed25519 key files from both Macs and re-test `just build` and activation.
5. Phase 6: rotate every value at its issuer, file by file, one ledger row per secret.
6. VPS: create the new PQ key on the host and clear each secret. The VPS file keeps only the VPS key and the
   off-host PQ recipients.

On both classes, put a value into the encrypted file before its declaration ([secrets.md](secrets.md), the bullet
on `just nixos-eval`).

## Wiring that must change

| Place | Today | After the migration |
|---|---|---|
| `modules/secrets.nix` | `age.sshKeyPaths` with the passwordless key file | `age.keyFile` pointing at the Secure Enclave identity file; `sops.age.plugins` with `age-plugin-se` |
| `modules/nixos-secrets.nix` | `age.sshKeyPaths`, key made by `ssh-keygen -t ed25519 -N ""` | `age.keyFile` with the PQ key file; header comment with `age-keygen -pq` |
| `modules/shells.nix` | `SOPS_AGE_SSH_PRIVATE_KEY_FILE` in `home.sessionVariables` | `SOPS_AGE_KEY_FILE` pointing at the identity file |
| Shell `PATH` | sops finds no `age-plugin-tagpq` | `pkgs.age` on PATH, so sops can encrypt to `age1tagpq1…` until sops supports tag recipients natively |
| `+sops-edit-keys`, `+sops-edit-secrets` | rely on the SSH identity | rely on the plugin identity; prompt per file |
| `justfile`, `_sops-preflight` | fails when a file has no ssh-ed25519 recipient | checks for a recipient this Mac's identity opens |
| `.sops.yaml` | both forms per Mac, PGP recovery key | `age1tagpq1…` per Mac, backup recipient; VPS rule with `age1pq1…` |

## Docs that become wrong after the migration

- [secrets.md](secrets.md): the decryption key `~/.ssh/id_ed25519_sops_nopw`, the export of
  `SOPS_AGE_SSH_PRIVATE_KEY_FILE`, the NixOS key path and the trap about listing the `age1…` conversion.
- `.sops.yaml`: the comment on the VPS rule about the server's ed25519 key.
- `infra/Architecture.md`, section 5 and the section "Why SOPS, not 1Password?": the key design.
- `infra/README.md`: "No per-machine key setup is needed".
- [ionos-vps.md](ionos-vps.md): the recovery procedure does not yet say that the VPS file needs a new key after a
  reinstall.
- `justfile` `_sops-preflight` and `modules/shells.nix`: comments and logic for the SSH identity.

## Measurement: does `!` mode get a terminal?

The apply mode of every mutating script needs `/dev/tty`. Until this slot holds a dated result, apply commands run
in the user's own terminal window, never through Claude Code's `!` mode. The command the user types: skill
reference `leak-safety.md`, section "Apply Route".

Result: not measured yet.

## Origin, rationale, limits

Origin: the user's request of 2026-12-06. It asks for a Secure Enclave key on the Macs and a backup on a YubiKey
or in 1Password. It allows a key on the VPS disk with only the needed secrets, each cleared. It sets the migration
for early 2027 and puts environment-specific content into the repository docs, not into the skill. The facts come from the survey and the source checks of
2026-12-06 named in each section. The rule that a clearance never carries over follows the global rule
`third-party-data.md`.

Rationale: any one recipient opens a SOPS file, so one classical recipient makes the whole file harvestable.
Only new values end the exposure of the public history. The VPS is the one place where no better key store
exists; the clearance per secret keeps that exposure as small as the user decides. The marker tables let
the scripts enforce clearances and track rotation without reading values.

Limits: the counts and dates are a snapshot of 2026-12-06; the audit is the current truth. The backup medium and
the VPS method stay open until the user decides. Unconfirmed: decryption with a Secure Enclave key from a root
daemon, the Swift version in nixpkgs, which private keys the second Mac holds. Expiry: once the ledger is complete and the audit
reports every file as PQ hybrid with an unexposed data key, delete the sections Current state, Watch list,
Schedule and Wiring.
