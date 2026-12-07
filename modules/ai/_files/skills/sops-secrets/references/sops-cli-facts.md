# sops CLI Facts for Troubleshooting

Read this when sops behaves unexpectedly or prints an error.
The facts below were measured with sops 3.13.3 and age 1.3.2 on throwaway keys on 2026-12-06, unless a line names a source.
The scripts of this skill rely on them; a different sops version can behave differently.

## Flags and Config Lookup

- `--config` is a global flag and must come before the subcommand: `sops --config X encrypt ...`.
  `sops encrypt --config X` fails with "flag provided but not defined: -config", exit 1.
- `updatekeys` looks for `.sops.yaml` in the current directory and its parents, not in the directory of the file.
  Run from another directory, it applied the rules of a different config and removed a recipient.
  `sops --config <repo root>/.sops.yaml updatekeys -y FILE` uses the named config, also from a directory with its own `.sops.yaml`; `sops --config X rotate -i FILE` is accepted too (both exit 0).
  Commands handed to the user therefore name the config: [operations.md](operations.md), section "Commands for the User".
- A config that leads to no change makes `updatekeys` print `File ... already up to date` and exit 0. That is a silent no-op, not a confirmation that the intended config was read.
- `updatekeys -y` makes the file match the whole creation rule: it adds missing recipients and removes every recipient that the rule lacks. Adding one recipient to a rule that drifted from the file therefore also removes others. `sops-add-recipient.py` predicts this and refuses without `--accept-drift`.
- `sops --version --disable-version-check` is valid on 3.13.3 (exit 0) and makes no network request for the version check.
- `sops filestatus FILE` exists and reports whether a file is encrypted. The audit does not use it; its own parser fails closed instead.

## Writing Values

- `sops set --value-stdin FILE INDEX` expects JSON on stdin. A raw string fails with `Value for --set is not valid JSON`, exit 7; the message does not contain the value. Strings must arrive JSON-quoted.
- The index syntax is `'["a"]["b"]'`; missing parents are created. A key name with a double quote is stored with a literal backslash, so the scripts refuse such names.
- `decrypt --extract` of a string writes raw bytes without a newline; an integer gets a trailing newline. A pipe consumer cannot tell `"5"` from `5`. Do not pipe `--extract` into `set`.
- `set`, `unset`, `rotate -i` and `updatekeys` rewrite the file in place with a truncating write (`os.Create`; same inode before and after). A kill or a full disk between truncate and write can leave the file empty or cut. The scripts copy the file into a backup run directory first.
- `unset` of a nested key leaves the empty parent map (`["a"]["b"]` removed leaves `a: {}`). Other ciphertexts stay unchanged.
- Encrypting `{}` gives a valid file that holds only the `sops:` block; `set` works on it afterwards. Empty input fails: "File cannot be completely empty", exit 92.
- `--output FILE` creates the file with mode `0666 & ~umask` (0644 under umask 022). A file created this way from decrypted data is world-readable.

## Keys and Recipients

- `updatekeys` keeps the data key: values, IVs, `mac` and `lastmodified` stay byte-identical; only the recipient stanzas change.
- `rotate -i` makes a new data key: every `data` and `tag` changes, the `mac` changes, the initialization vector (IV, field `iv`) of each value stays. Neither command changes a value.
- sops accepts a file with both `age1pq1…` and `age1…` recipients; either key alone decrypts it. The `age` CLI refuses that mix.
- `ecdsa-sha2-nistp384` is rejected: "unknown recipient type". Elliptic-curve (EC) keys above 256 bit can reach sops only through OpenPGP (PGP) or a cloud key service.
- A recipient `age1<name>1…` (a second "1") goes to the plugin `age-plugin-<name>` on `PATH`. A missing plugin fails with `"<name>" plugin not found`.
- The age plugin terminal UI in age v1.3.1, the version that sops 3.13.3 vendors, reads a token PIN (personal identification number) or a confirmation from `/dev/tty`.
  It falls back to stdin only when stdin is a terminal.
  Otherwise it fails with "standard input is not a terminal, and /dev/tty is not available" (<https://github.com/FiloSottile/age/blob/v1.3.1/plugin/tui.go> and <https://github.com/FiloSottile/age/blob/v1.3.1/internal/term/term.go>, read 2026-12-06). Plugin messages reach stderr with the prefix `age: <name> plugin: `.

## Error Shapes

- A failed decrypt prints a multi-line message: `Failed to get the data key required to decrypt the SOPS file.`, then one block per key group (`Group 0: FAILED`), then indented lines that start with `| ` and name each recipient and the reason. It ends with the key locations sops searched, including the home directory path. Missing identity, wrong `PATH` for a plugin, and a removed recipient all produce this shape; read the `| ` lines for the cause.
- `Key not found: <name>` from `unset` names only the key path.
- `error loading config: no matching creation rules found` also appears with an explicit `--age` when a config exists but has no rule for the path.
- `MAC mismatch. File has …, computed …` (exit 51) carries unsalted SHA-512 hashes of the plaintext values. Treat that line as secret: [leak-safety.md](leak-safety.md), section "Error Texts".

## Tool Versions

| Fact | Source, read 2026-12-06 |
|---|---|
| sops parses `age1pq1` recipients from 3.12.0; the first published release is 3.12.1 of 2026-02-22 | <https://github.com/getsops/sops/blob/main/CHANGELOG.md> |
| sops 3.13.3 routes every `age1` string with a second `1` to the age plugin named by its prefix | <https://github.com/getsops/sops/blob/v3.13.3/age/keysource.go> |
| To encrypt to `age1tagpq1`, an executable `age-plugin-tagpq` must be on `PATH`; the nixpkgs package `age` 1.3.2 ships it | run 2026-12-06; `ls` of the package's `bin` |
| Native tag recipients in sops: issue #2129, open | <https://github.com/getsops/sops/issues/2129> |
| sops 3.13.3 vendors `filippo.io/age` v1.3.1 | `go.mod` at tag `v3.13.3` |
| age 1.4.0 (2026-12-01): `age-keygen` defaults to PQ keys; tag recipients now produce `p256tagv2` and `mlkem768p256tagv2` stanzas; hardware plugins must update to decrypt them | <https://github.com/FiloSottile/age/releases/tag/v1.4.0> |

These versions change quickly; check the watch list in [migration.md](migration.md) before you rely on a row.

## Origin, Rationale, Limits

Origin: measurements on throwaway age keys with sops 3.13.3 and age 1.3.2 on 2026-12-06, repeated by a second agent the same day.
Source reading of sops at tag `v3.13.3` (<https://github.com/getsops/sops>) and of age at tag v1.3.1, read 2026-12-06.
The `--version --disable-version-check` result is a reviewer measurement of the same day; the run of `--config` with `updatekeys` and `rotate` from a subdirectory with its own `.sops.yaml` is a measurement on throwaway keys of the same day.
Rationale: each fact explains a failure that looks like something else, such as a lost recipient after `updatekeys` from the wrong directory, or an empty file after an interrupted write.
Limits: only YAML and, for encrypt, dotenv were run; `set` and `unset` on dotenv, ini and binary files are unconfirmed.
Whether `rotate` keeps the IV by design is unconfirmed (observed, not read in source).
Expiry: recheck each line when the sops version changes.
