---
name: linux-sandbox
description: "Choose and set up a sandbox for a program or service on Linux with Nix: jail.nix, nixpak, bubblewrap (bwrap), landrun, firejail, systemd-nspawn and NixOS containers, Podman Quadlet, systemd hardening, systemd-run, microvm.nix. Use when someone wants to sandbox, jail or isolate a program, a service or an OCI image, or asks which of these tools fits. Linux hosts; on macOS only microvm.nix (through vfkit) applies. For finding or running packages, use nix-shell."
---

# Linux sandboxes with Nix

This skill picks the isolation tool for a program or service on Linux, by what you isolate (one
program, a service, an OCI (Open Container Initiative) image, a whole operating system) and how
strongly. Facts were read on 2026-12-04; each reference file names its sources.

Not covered: running a package without isolation (skill `nix-shell`).

## Decision table

| Case | Pick | Fallback |
|---|---|---|
| One untrusted CLI or GUI program for a user | jail.nix; nixpak when the program needs the XDG Document portal (file dialogs without binding the home directory), network access isolated through pasta (a user-mode networking tool, references/other-tools.md) instead of none or full, or Wayland protocol filtering | landrun (Landlock only); avoid firejail (setuid-root wrapper). Ubuntu: see Traps |
| Long-lived service on NixOS | `systemd.services.<name>` plus `serviceConfig` hardening, audited with `systemd-analyze security` | `containers.<name>` with `privateUsers = "pick"` and `privateNetwork = true` |
| Existing OCI image as a service | Quadlet: untrusted image: rootless via Home Manager `services.podman.*` with sub-ID ranges and linger (references/containers.md, "Rootless prerequisites on NixOS" or "On other distributions"); trusted image that needs root: rootful via the [quadlet-nix](https://github.com/SEIAROTg/quadlet-nix) flake (option names not verified) | `virtualisation.oci-containers` with `podman.user`; `autoSubUidGidRange = true` and `linger = true` in `users.users.<name>` |
| One-off sandbox from the shell | `bwrap` or `landrun`, no root | `systemd-run -p DynamicUser=yes -p ...` run as root, never `--user` (see Traps) |
| Strongest isolation | microvm.nix (a full VM under a hypervisor such as qemu or cloud-hypervisor; references/other-tools.md) | `systemd-vmspawn` |

## Platform matrix

| Platform | Available |
|---|---|
| NixOS only | `containers.<name>`, `nixos-container`, `programs.firejail.wrappedBinaries`, quadlet-nix (rootful unless `rootlessConfig.uid` is set; option names not verified), `virtualisation.oci-containers`, declarative `serviceConfig` hardening |
| Any Linux with Nix | jail.nix, nixpak, bwrap (each needs unprivileged user namespaces), landrun (kernel 5.13 or later for filesystem rules, 6.7 for TCP, 7.2 for UDP), microvm.nix, Home Manager `services.podman.*`; with systemd: `systemd-run`, `systemd-vmspawn`; quadlet-nix through Home Manager: not verified outside NixOS |
| macOS | only microvm.nix, with vfkit (a CLI that starts VMs through the macOS Virtualization framework) as the hypervisor |

## Traps

- **nspawn and NixOS containers without user namespaces are no security boundary.**
  `privateUsers` defaults to `"no"`. Set `privateUsers = "pick"` and `privateNetwork = true` for
  untrusted code (references/containers.md).
- **`buildFHSEnv` is no sandbox.** Every `unshare*` flag defaults to false.
- **`virtualisation.quadlet` is not in nixpkgs.** It comes only from the quadlet-nix flake.
- **Ubuntu 24.04 and later block unprivileged user namespaces through AppArmor**
  (`kernel.apparmor_restrict_unprivileged_userns`). bwrap, jail.nix and nixpak may fail there
  (inference, not verified for Nix-built bwrap paths). Use landrun (works there: inference), or ask
  the administrator for an AppArmor profile that allows user namespaces for the bwrap binary the
  jail uses (Ubuntu page
  <https://discourse.ubuntu.com/t/understanding-apparmor-user-namespace-restriction/58007>, read on
  2026-12-04). Its store path changes with every bubblewrap update; the jail's wrapper script
  `result/bin/<jail name>` holds it (inference: references/other-tools.md, section bubblewrap,
  says the script holds the `bwrap` command line). Never switch the restriction off yourself: the same page
  says "an imperfect protection remains better than no protection at all".
- **`systemd-run --user -p ...` does not reliably apply filesystem sandboxing:** per
  systemd.exec(5), the user manager applies such settings only in a user namespace
  (`PrivateUsers=`: implicit for the settings whose entry says so, such as `ProtectHome=`; with an
  explicit `PrivateUsers=true` "most" others work, and the page does not say which), some not at
  all; which ones a `--user` command gets was not tested
  (references/systemd-hardening.md). Run `systemd-run -p ...` as root instead; if your instructions
  forbid running sudo (the nix-darwin repository's `AGENTS.md` does; see references/jail-nix.md for
  how to tell whether you are in it), print the command for the user to run.
- **jail.nix applies no seccomp filter unless you add `add-seccomp`.**
- **landrun only warns when a default restriction is missing.** It refuses to start only when an
  explicit option cannot be enforced, unless `--best-effort` is passed: then it skips explicit
  options it cannot enforce with a warning and, without Landlock, runs unsandboxed (landrun
  README). Never pass `--best-effort` for a sandbox that must hold.

## How to verify a sandbox

A sandbox that starts does not yet isolate. For a jail.nix jail (combinators: its permission
entries, references/jail-nix.md):

0. Check that unprivileged user namespaces work: `unshare --user --map-root-user true` exits 0
   (adapted from unshare(1), util-linux 2.39, not run). On Ubuntu, AppArmor may still block bwrap
   itself.
1. Define a probe next to the jail:
   `probe = jail "probe" pkgs.bash (c: with c; [ <the jail's combinators> (add-pkg-deps [ pkgs.curl ]) ]);`
   `<the jail's combinators>` is a placeholder for the jail's own list. The probe adds curl because
   the base set puts only `/bin` and coreutils on `PATH`; without curl, the probe fails for the
   wrong reason. In a flake, put it in the jail's `packages.<system>` output and run
   `nix build .#probe` on a host of that system (creates `result/`). In a NixOS or Home Manager
   module, add it to the jail's package list, apply the configuration, run `probe` on the target
   host. In the nix-darwin repository (jails go into Home Manager aspects there, not into its
   `packages` output; an aspect is one flake-parts module per feature that exports
   `flake.modules.<class>.<name>`; here the class is `homeManager`), add the probe to the same
   `home.packages` list as the jail (references/jail-nix.md, section
   "How to add a jail in this repository", step 3); the user runs it after deploying.
2. `cd` to an empty scratch directory outside `~` (such as one from `mktemp -d`), so that
   `mount-cwd` (binds the working directory read-write) does not bind a directory under `~`. With
   `LANG`, `HOME` and `TERM` set (the base set aborts otherwise), run each check with
   `<probe> -c '<command>'` (`<flake dir>/result/bin/probe`, or `probe` on `PATH`):
   - network: if the jail has neither `network` nor `share-ns "net"`, `curl -sS https://example.org`
     must fail with a resolve or connect error. If the jail has `network`, curl succeeds; skip this
     check.
   - home: `ls -A ~` lists none of the host's home files, except paths the jail binds itself
     (`persist-home`, binds under `~`).
   - environment: `env` shows `LANG`, `HOME`, `TERM`, `PATH`, the variables bash sets itself (for
     example `PWD`, `SHLVL`, `_`) and what the combinators add; any other host variable is a leak.
3. For a systemd unit, read `systemd-analyze security <unit>`.
   `systemctl show <unit> -p ProtectSystem,PrivateNetwork` lists the configured values, not their
   effect. To test an effect as root (or print the commands, see Traps), run the probe twice with
   a transient unit: first without the property (it must succeed; if it fails, the test proves
   nothing), then with `-p ProtectSystem=strict` (it must fail):
   `systemd-run [-p ProtectSystem=strict] --wait sh -c 'touch /usr/.probe && rm -f /usr/.probe'`.
   With `--wait`, `systemd-run` prints the exit code of the main process and returns the value
   "propagated from the service" (systemd-run(1), systemd 257~devel). The transient unit may not find `touch` or `rm` on its `PATH`; if the first
   run fails with "command not found", pass the absolute paths from `command -v touch` and
   `command -v rm` (inference, not run). Do not add `DynamicUser=yes` (an unprivileged write fails
   anyway). This tests the property, not the unit; tests for other properties are not covered here.
4. landrun: no verified check here; start from the landrun README
   (<https://github.com/Zouuup/landrun>).

## References

- [references/jail-nix.md](references/jail-nix.md): jail.nix input, API, defaults, use in a flake and in the nix-darwin repository.
- [references/jail-nix-combinators.md](references/jail-nix-combinators.md): all 60 combinators (8 rows checked by hand, the rest extracted mechanically).
- [references/containers.md](references/containers.md): NixOS containers, nspawn, Quadlet, oci-containers, rootless setup.
- [references/systemd-hardening.md](references/systemd-hardening.md): `serviceConfig`, `systemd-analyze security`, `systemd-run`, portable services, `systemd-vmspawn`.
- [references/other-tools.md](references/other-tools.md): nixpak, landrun, microvm.nix, firejail, bwrap, `buildFHSEnv`.

## Origin, rationale, limits

Origin: requested on 2026-12-04 by the maintainer of the nix-darwin repository that ships this
skill (no written record), to record jail.nix and its alternatives; the decision table was
reviewed by the maintainer on 2026-12-04.
Rationale: each trap fails silently or looks safe while it is not. The decision table keeps an
agent from forcing one tool onto a case another tool fits better.
Limits: Linux hosts, except microvm.nix on macOS through vfkit. The checks of "How to verify a
sandbox" follow from the sources; nobody ran them on a Linux host for this skill (2026-12-04). That
a probe's permissions may be a function of the combinators comes from `<jail.nix>/lib/jail.nix`
lines 15-27, where `<jail.nix>` is the root of the jail.nix source (commit `7cd53ac`,
references/jail-nix.md).
Versions and maintenance states are those of 2026-12-04; re-check each one before you act on it:
nixpkgs versions and options with `+nix-query` (the CLI of skill `nixos`; without it,
search.nixos.org or `man configuration.nix`), upstream versions at the sources each reference names.
