# systemd sandboxing: hardening, systemd-run, portable services, vmspawn

This file covers the sandbox settings that systemd applies to a single service. It also covers
ad-hoc sandboxed processes with `systemd-run`, and two heavier systemd tools: portable services
and `systemd-vmspawn`. Verified on 2026-12-04. systemd v262.2 was released on 2026-11-05 (GitHub
release `v262.2` of systemd/systemd, read with `gh api` on 2026-12-04) and is the version in
nixpkgs on that day (`+nix-query info systemd`; `+nix-query` is the CLI of skill `nixos`, and
search.nixos.org or `man configuration.nix` serve the same purpose).

Sources:

- systemd.exec(5), latest: <https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html>.
- systemd.exec(5), systemd-analyze(1), systemd-run(1) and systemd.unit(5) as read in the offline
  DevDocs index (`+devdocs page man ...`) on 2026-12-04. `+devdocs` is the CLI of skill `devdocs`; `man` on a
  Linux host serves the same purpose. That copy is from systemd 257~devel, older than v262.2;
  the wording of a later version may differ.
- systemd-vmspawn(1), latest (systemd 262):
  <https://www.freedesktop.org/software/systemd/man/latest/systemd-vmspawn.html>, read online on
  2026-12-04.
- Portable services: <https://systemd.io/PORTABLE_SERVICES/>.

## Per-service hardening

| Setting | Effect, from systemd.exec(5) |
|---|---|
| `DynamicUser=` | allocates a user and group when the unit starts and releases them when it stops |
| `ProtectSystem=` | `true`: `/usr/`, `/boot` and `/efi` read-only; `"full"`: also `/etc/`; `"strict"`: the whole file system read-only except the API file systems (`/dev`, `/proc`, `/sys`) |
| `PrivateNetwork=` | a new network namespace with only the loopback device `lo` |
| `SystemCallFilter=` | a list of allowed system calls; any other call kills the process with SIGSYS; a leading `~` turns it into a deny list |
| `RootDirectory=` | sets the root directory of the executed processes (`pivot_root` or `chroot`) |
| `RootImage=` | like `RootDirectory=`, but mounts a block device or image file |

On NixOS, set them in `systemd.services.<name>.serviceConfig` (option checked with `+nix-query` on
2026-12-04):

```nix
systemd.services.my-service.serviceConfig = {
  DynamicUser = true;
  ProtectSystem = "strict";
  PrivateNetwork = true;
};
```

systemd.exec(5) has many more sandbox settings; this table lists only six common ones.

### How to harden a service on other distributions

A drop-in file adds settings without editing the distribution's unit file. Root runs every step.

1. Run `systemd-analyze security <unit>` and note the overall exposure score (see "Audit").
2. Create `/etc/systemd/system/<unit>.service.d/<name>.conf` with a `[Service]` line and
   the settings from the table above, one `Key=value` per line, for example
   `ProtectSystem=strict` and `PrivateNetwork=yes`. Leave out `DynamicUser=yes` for a service that
   owns files as a fixed user: it changes the user and implies `ProtectSystem=strict` and a
   read-only home (`ProtectHome=read-only`; systemd.exec(5), `DynamicUser=`).
3. Run `systemctl daemon-reload`.
4. Run `systemctl restart <unit>`: the settings apply from the next start of the service
   (inference).
5. Run `systemd-analyze security <unit>` again and compare the score with the one from step 1
   (systemd-analyze(1)).

### Audit

`systemd-analyze security <unit>` checks the security and sandboxing settings of a service unit.
It assigns each setting an exposure level and computes an overall exposure from 0.0 to 10.0;
high means little sandboxing. Without a unit name, it shows a short table for all loaded
long-running services. systemd-analyze(1) adds that it "only analyzes the per-service security
features systemd itself implements". So a low score does not prove the service safe, and a high
one does not prove it vulnerable.

## `systemd-run`

`systemd-run` starts a command in a transient service or scope unit. `-p <Setting>=<value>` sets
unit properties, such as the hardening settings above.

`systemd-run` behaves differently under the system manager and the user manager:

- **As root**, the system manager applies the settings as in a service file. Without
  `DynamicUser=yes` or `--uid=` the command runs as root: systemd.exec(5) gives `User=` the
  default "root" for system services. `DynamicUser=yes` implies `ProtectSystem=strict`,
  `ProtectHome=read-only` and `PrivateTmp=`, so the command can write only to its private `/tmp`
  and `/var/tmp` and to directories allowed with `ReadWritePaths=` or `StateDirectory=`; the same
  page says not to use `BindPaths=` with `DynamicUser=` (systemd.exec(5), offline copy).
  `ProtectHome=yes` makes `/home`, `/root` and `/run/user` "inaccessible and empty"
  (systemd.exec(5), offline copy); that an explicit `yes` replaces the implied `read-only` is not
  stated there (not verified).
- **With `--user`**, the user manager applies filesystem settings only inside a user namespace:
  `PrivateUsers=` is implicit for the settings whose entry says so, such as `ProtectHome=`; with
  an explicit `PrivateUsers=true` "most" others work, and the page does not say which (quotes
  below). systemd.exec(5) (offline copy, systemd 257~devel, read on 2026-12-04) says that in
  user services "the various settings requiring file system namespacing support (such as
  `ProtectSystem=`) are not available", but that "most namespacing settings ... will work when
  used in conjunction with `PrivateUsers=true`". For `RootDirectory=` and `ExtensionDirectories=`
  it says they work in per-user instances, "in which case `PrivateUsers=` is implicitly enabled"
  (this needs unprivileged user namespaces). For others, such as `RootImage=`, `ProtectProc=`,
  `MountImages=` and `ExtensionImages=`, it says they are "not supported" there. Features the
  kernel lacks are "gracefully turned off", with no error. Which settings a given `--user`
  command really gets was not tested. Never use `--user` for a sandbox that must hold.

### How to run one command in a sandbox

1. You choose the working directory. The command starts in `/` unless you pass
   `--working-directory=<dir>` or `--same-dir` (`-d`, the caller's directory) (systemd-run(1);
   `WorkingDirectory=` in systemd.exec(5)). With `ProtectHome=yes`, `/home`, `/root` and
   `/run/user` are inaccessible and empty, so `--same-dir` from a directory under `/home` fails
   (inference). `DynamicUser=yes` implies `PrivateTmp=` (systemd.exec(5)), so the command does not
   see the caller's `/tmp` either.
2. You decide who runs the command: it needs root. Run it with `sudo`, or, if your instructions
   forbid running sudo (the nix-darwin repository's `AGENTS.md` does; see
   [jail-nix.md](jail-nix.md), section "In the nix-darwin repository that ships this skill", for
   how to tell whether you are in it), print the command for the user to run.
3. Root runs
   `systemd-run -p DynamicUser=yes -p ProtectSystem=strict -p ProtectHome=yes -p PrivateNetwork=yes --pty <command>`
   (or `--wait --pipe` instead of `--pty`; not run for this file). `--pty` connects the command's
   input and output to your terminal through a pseudo TTY; `--pipe` passes on the file
   descriptors of `systemd-run` itself, and `--wait` waits until the service ends (systemd-run(1),
   offline copy, systemd 257~devel).

How to hand input files to the command is not covered here; see systemd.exec(5), `DynamicUser=`,
`ReadOnlyPaths=` and `BindReadOnlyPaths=` (not verified for this use).

## Portable services

`portablectl attach <image>` attaches a portable service image to the host's systemd. Portable
services "do not provide a fully isolated environment" (<https://systemd.io/PORTABLE_SERVICES/>).
The profiles are `default`, `strict`, `nonetwork` and `trusted`.

## `systemd-vmspawn`

systemd-vmspawn(1) says it starts a virtual machine from an OS image, "similar to
systemd-nspawn(1), but launches a full virtual machine instead of using namespaces". It runs the
image in QEMU (its options refer to qemu processes and QEMU firmware); `--kvm=` detects KVM (the
Linux kernel hypervisor) automatically unless set. Without root, it registers with the user
manager by default, so it can run without root (inference from `--system`, `--user`); TAP (virtual network
device) networking needs root ("root privileges are required to use TAP networking"). It is the
systemd fallback when microvm.nix does not fit. It needs a root file system disk image
(`--image=`) or a directory (`--directory=`); this skill does not show how to build either with
Nix.

## Origin, rationale, limits

Origin: requested on 2026-12-04 by the maintainer of the nix-darwin repository that ships this
skill (no written record); the manual pages and pages listed under Sources. The drop-in procedure follows
systemd.unit(5) (offline copy, systemd 257~devel): the `.conf` files of the drop-in directory
`<unit>.service.d/` are parsed after the unit file, "each drop-in file must contain appropriate
section headers", and after `systemctl daemon-reload` the new configuration
"might not be in effect immediately"; it does not say when a running service picks it up.
Rationale: the user manager applies filesystem settings only through a user namespace,
refuses some of them and turns off missing kernel features without an error. Hence
the rule "run `systemd-run` as root, never `--user`": with `--user`, a command that names a
filesystem sandbox may not get it, and nothing says so. `DynamicUser=yes` keeps the command
itself from running as root.
Limits: systemd on Linux only. The `serviceConfig` example sets three settings; it is not a
complete hardening profile. The `systemd-vmspawn` facts were read in systemd-vmspawn(1) for
systemd 262 on 2026-12-04; nobody ran it for this file.
