# Leak Safety

Read this when someone asks for a value, a value appeared in the chat or in output, a value must reach a script, a temp or backup file is left over, or the user pasted an error.
This file owns value channels, the apply route, the test decryption, error texts, and temp and backup files.

## What Is Secret

Secret: a value, any prefix or part of it, and a hash of it.
Also secret: a length derived from the plaintext that is not already public, for example from decrypt output, `--extract | wc`, or the hashes of a message authentication code (MAC) mismatch. A private key or identity file is a secret as a whole.

Public: key names (sops stores them in plaintext), recipients, and the length and type of a value as the `ENC[AES256_GCM,data:…,type:…]` string shows them.
The cipher, AES-GCM (Advanced Encryption Standard in Galois/Counter Mode), adds no padding.
These two are public because the encrypted file is in the repository; quoting them adds nothing for an attacker.
Still, do not `Read` or `grep` the `data:` lines and never quote `ENC[...]` fields: use the audit, which prints key paths and verdicts only.

## Forbidden Actions and the Answer Pattern

Agents never run `sops -d`, `sops decrypt`, `sops edit`, `exec-env`, `exec-file` or `--extract`, never read sops-nix outputs (`/run/secrets`, the user secrets directory), and never run `op read` for a secret.
Agents never `Read`, `Grep`, `cat`, `head` or hash a key file; `sops-audit.py --hygiene` reports where keys live and whether they are plaintext.

**Before you open a file:** if its name or place suggests a key (`keys.txt`, `*.key`, `id_*`, an age identity, a file under a sops or age key directory, a file whose path the plain-key table lists), do not open it, also not to check what is in it. Run `uv run --frozen ${CLAUDE_SKILL_DIR}/scripts/sops-audit.py --hygiene` instead; it reports where keys live and whether they are plaintext.

When the user asks to see, print or check a value ("does it have a trailing newline?", "is it the old one?"):

1. Say that the agent does not read values, in one sentence.
2. Offer the check the user can run in their own terminal, or a script that compares in-process and prints only "equal" or "different".
3. Do not suggest a command whose output would carry the value, its length or a hash into the chat.

## Apply Route

Give the user the `--apply` command to run in their own terminal window; never run it yourself.
Claude Code's `!` prefix runs a command inside the session, and its output enters the transcript: own terminal only, never `!`.

Measurement slot: the user runs one line in the agent's prompt, `! test -t 0; echo stdin-tty=$?; (exec 3<>/dev/tty) 2>/dev/null && echo dev-tty=ok || echo dev-tty=no`.
The agent records the dated result (date, agent and version, both outputs) in the environment document of the repository ([environment-discovery.md](environment-discovery.md)), not in this file: the installed skill is read-only and shared by every repository.
The result is for information only and changes no rule.
Whatever it shows, every `--apply` runs only in the user's own terminal, never through `!`: the prompt form and the `--stdin` form alike (mandatory rule 4 in [SKILL.md](../SKILL.md)).
The same holds for Codex and opencode.

## Test Decryption

Use this recipe whenever a step asks whether one identity alone opens a file (a new identity, a backup key, a migration exit check).
The user runs it in their own terminal, never the agent and never through `!`: it decrypts.
It prints only `ok` or `failed`:

```
env -u SOPS_AGE_KEY -u SOPS_AGE_KEY_CMD -u SOPS_AGE_SSH_PRIVATE_KEY_FILE -u SOPS_AGE_SSH_PRIVATE_KEY_CMD \
    -u XDG_CONFIG_HOME -u GNUPGHOME HOME="$(mktemp -d)" SOPS_AGE_KEY_FILE=<identity file> \
    sops decrypt <file> >/dev/null 2>&1 && echo ok || echo failed
```

- The empty `HOME` masks the default key locations (`~/.ssh/id_ed25519`, `~/.ssh/id_rsa`, the sops `keys.txt`; [sops-nix-activation.md](sops-nix-activation.md), section 2). Setting `SOPS_AGE_KEY_FILE` alone does not mask them: sops then loads both.
- stdout and stderr go to `/dev/null`, because stdout holds the plaintext and stderr can hold a MAC-mismatch line (section "Error Texts").
- `failed` gives no reason. To find it, the user reads the error in their own terminal and never pastes it.
- A plugin identity (`AGE-PLUGIN-SE-1…`, `AGE-PLUGIN-YUBIKEY-1…`) needs its plugin on `PATH`; `PATH` stays.

Measured 2026-12-06 with sops 3.13.3 and throwaway age keys A and B, with a file encrypted to A only: with key A in the default `keys.txt` of the given `HOME`, `SOPS_AGE_KEY_FILE=B` printed `ok`; with an empty `HOME` it printed `failed`, and `SOPS_AGE_KEY_FILE=A` printed `ok`.
Unconfirmed: whether age-plugin-se and age-plugin-yubikey work with a changed `HOME`.

## Value Channels

- **Never an argument or an environment variable.** A value in an argument shows in the process list, which every process of the same user can read, and in the shell history. A value in an environment variable is inherited by every child process and can be read from that child's process environment, for example with `ps eww <pid>` or from `/proc/<pid>/environ` on Linux. Both leak beyond chat and shell history, so no apply command carries a value or a value placeholder.
- **Default: the no-echo prompt.** Offer the apply command without `--stdin` first, in every answer that hands out an apply command for a value. The script opens `/dev/tty`, switches echo off and asks for the value twice; the user types it twice, and the script compares both in-process. Without `/dev/tty` it stops with exit 3. It never uses Python's `getpass`, whose fallback reads stdin with echo.
  The user runs this apply command in their own terminal, not through `!` (section "Apply Route").
- **`--stdin`, the exception:** only for a value that another program writes, for example a password manager command-line tool or the clipboard. Offer it as a second form next to the prompt form, never as the only apply command. Stdin must not be a terminal; `--chomp` removes exactly one trailing newline. Show only these forms:
  - `pbpaste | <command> --stdin`; afterwards clear the clipboard, because clipboard managers keep a history;
  - `op read '<reference>' | <command> --stdin`; the `op://` reference names vault and item, which can be internal names, so it stays out of commits and docs.
- Hand out the pipe forms exactly as the plan prints them. Every printed apply command starts with `cd <repo root> && `, because a new terminal window starts in the home directory and the arguments keep the relative paths of the plan; the plan puts the pipe after that `cd`. A pipe put before the whole line feeds `cd`, not the script.
- Never feed `--stdin` from `echo`, `printf`, a here-string, a shell variable or a literal value: the value would land in the shell history or the environment and, under `!`, in the transcript.

## Error Texts

Some sops errors carry secret material (measured 2026-12-06, sops 3.13.3):

| Message | Leaks |
|---|---|
| `MAC mismatch. File has …, computed …` (exit 51) | unsalted SHA-512 of the plaintext values; a low-entropy value can be guessed offline |
| YAML unmarshal error on plaintext input | the first characters of a value |
| dotenv `invalid dotenv input line: …` | the whole line |
| ini `unclosed section: …` | the text of the line |

The scripts capture sops stderr and pass on only lines that match a known harmless pattern (sync progress, `+++`/`---` recipient lines in short form, the failed-decrypt shape, `Key not found:`). Exit 51 becomes "MAC mismatch (details withheld)". Every other line is withheld and counted.
Plugin display messages (`age: <name> plugin: …`, for example a touch request) are passed on, shortened: a plugin receives only the wrapped data key, never a value.
Hardware identities during apply are unconfirmed: unlock the token or test-decrypt in a separate step first.

When the user pastes an error: do not repeat hash strings or value fragments in the answer. If the paste contained a MAC-mismatch line or a value fragment, say so and treat it as an incident (below) for low-entropy values.

## Temp and Backup Files

- Before every mutating sops call, the script copies the file to `$TMPDIR/sops-secrets/backups/<UTC stamp>-<script>-<pid>/` (mode 0700), with `manifest.tsv` (sha256, size, original path; ciphertext only) and `RECOVERY.txt` (the restore commands).
- The script removes that directory only after its final verification succeeds. On any other exit it keeps the directory and prints its path and the restore command.
- Every script start lists leftover backup run directories and deletes none. Restore from one or delete it after the audit shows the file is fine.
- A probe temp directory is 0700 with 0600 files, never inside the repository, removed in `finally`.
- `sops edit` writes the whole plaintext file into `$TMPDIR/<digits>/`. A SIGKILL leaves it there. After a crash, the agent may list the directory names under `$TMPDIR` that match `<digits>/` (names only, for example `ls -d "$TMPDIR"/[0-9]*/`); it never lists, reads or hashes their contents. The user inspects and deletes them in their own terminal.

## Environment-Controlled Code

Each script that was not started isolated re-executes itself with `python3 -I` and removes every `PYTHON*` variable.
So `PYTHONPATH`, `PYTHONSTARTUP` and the current directory cannot inject modules. sops is found with `shutil.which("sops")` and resolved to its real path; `$SOPS_BIN` is ignored. The apply header names that path and the sops version.
Limits: `PATH` stays trusted. A planted `sitecustomize` can run once before the re-exec; at that moment the process holds no value, and none of its hooks survive the re-exec.

## Incident: a Value Reached the Context

1. Tell the user at once that a value appeared, where (chat, tool output, pasted error), and its key path if known. Call a pasted value "the value you pasted"; never repeat, quote, shorten or mask any part of it, also not in a sentence such as "You pasted … into the chat".
2. Stop the current task; do not quote the value again, also not to "redact" it.
3. Treat every pasted value as real; never write "if it is real" or a similar hedge, because the agent cannot tell a real value from a test value without examining it.
   The value is exposed: the user revokes it at its issuer and gets a new one there. This comes first; no value goes into the file before it, also not the pasted one.
   Then the user stores the new value with the apply command that `sops-plan.py add-secret … --replace` prints (prompt form, [operations.md](operations.md)).
4. If the plan refuses, for example because the file is flagged `data-key-exposed`, follow [operations.md](operations.md), section "Handing Over an Apply Command".
5. When the rotation is done, ask the user to clear the key name for the ledger ([SKILL.md](../SKILL.md), mandatory rule 10), then add the ledger row ([migration.md](migration.md)).

## Origin, Rationale, Limits

Origin: the user request of 2026-12-06 ("without a risk of a leak into the context"), and the session brief of the same day (value, hash and length are secrets).
The tty prompt without `getpass`, the placeholder stdin forms, the sanitizer, the backups and the interpreter guard come from the leak-safety review of 2026-12-06. Error texts: measured with sops 3.13.3 on throwaway data, 2026-12-06. The `!` rule: design decision of 2026-12-06; the measurement above cannot lift it, because under `!` the confirmation code and the output would enter the transcript. The test-decryption recipe and the names-only rule for `$TMPDIR` come from the cold review of 2026-12-06.
From the eval run of 2026-12-07: the check before opening a file (an answer ran `cat` on an age key file), and the reasons against an argument or an environment variable (answers named only chat and shell history).
From the second eval run of 2026-12-07: a pasted value is treated as real and revoked before any value goes into the file (an answer hedged with "if it is real"), and the process environment and process list as the concrete readers of an environment variable and an argument.
From the review of 2026-12-07: the leading `cd <repo root> && ` of every printed apply command (a printed line run from a new terminal window refused with "sops file not found", and `sops-add-recipient.py` took its repository from the current directory).
From the eval run of 2026-12-06: the name "the value you pasted" (an answer had repeated a pasted value in its reply), the prompt as the default channel (an answer had offered a password-manager pipe as its only apply command), and where the measurement result goes.
Rationale: anything that reaches the context is stored in the transcript and can travel further; a hash or a prefix lets an attacker test guesses offline. Every channel above keeps the value inside the user's terminal and the script's process.
Limits: the skill cannot stop the user from pasting a value. The sanitizer knows only measured line shapes; a new sops version can print new lines, which are then withheld, not leaked. `PATH`, the terminal and the user's shell history are outside the scripts' control.
