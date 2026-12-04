# Other tools: nixpak, landrun, microvm.nix, firejail, bwrap, buildFHSEnv

This file covers the sandbox tools besides jail.nix, containers and systemd: what each one
isolates, where it runs, and its known pitfalls. Verified on 2026-12-04; repository metadata
(licence, last push, releases) was read on that day. For landrun, firejail and bubblewrap, the
upstream version and its date come from the project's GitHub releases (`gh api`, 2026-12-04), and
`+nix-query info <package>` (2026-12-04) shows the same version in nixpkgs (`+nix-query` is the
CLI of skill `nixos`; without it, search.nixos.org serves the same purpose). Examples are taken from the upstream README files read on 2026-12-04;
none was run for this file.

## nixpak

- Source: <https://github.com/nixpak/nixpak>, licence EUPL-1.2, last push 2026-12-03, no releases,
  not in nixpkgs.
- Entry point: `nixpak.lib.nixpak { inherit lib pkgs; }`.
- Built on bubblewrap, like jail.nix. Its README names three optional integrations:
  xdg-dbus-proxy for D-Bus access control (policies per bus name), pasta for network isolation
  (pasta is a user-mode networking tool for unprivileged network namespaces, from the passt
  project), and wayland-proxy-virtwl for Wayland protocol access control. A Flatpak shim makes
  the Document portal usable, so a program can open and save files without a bind mount of the
  whole home directory. The README's example sets `flatpak.appId` ("needs to be set for Flatpak
  emulation"). The option names for the portal and for pasta were not read; see the nixpak README
  (<https://github.com/nixpak/nixpak>).
- Runs on any Linux with Nix and unprivileged user namespaces.
- jail.nix covers D-Bus filtering with `dbus { ... }` and `notifications` at the same levels as
  nixpak's `dbus.policies`; nixpak adds pasta, wayland-proxy-virtwl and the Document portal.

The flake input, from the nixpak README:
`inputs.nixpak = { url = "github:nixpak/nixpak"; inputs.nixpkgs.follows = "nixpkgs"; };`
(the README writes it inside an `inputs = { ... }` block). `sloth` is a module argument of the
nixpak configuration: its "sloth values" are resolved when the wrapper starts, not at build time,
`sloth.homeDir` is the user's home directory at run time, and `sloth.concat'` concatenates two
sloth values, such as `sloth.homeDir` and `"/Downloads"` (README, section "Sloth values").

Example, shortened from the nixpak README:

```nix
mkNixPak = nixpak.lib.nixpak { inherit (pkgs) lib; inherit pkgs; };
sandboxed-hello = mkNixPak {
  config = { sloth, ... }: {
    app.package = pkgs.hello;
    dbus.policies = { "org.freedesktop.DBus" = "talk"; };
    bubblewrap.network = false;
    bubblewrap.bind.ro = [ (sloth.concat' sloth.homeDir "/Downloads") ];
  };
};
# for a package list: sandboxed-hello.config.script ("Just the wrapped /bin/${mainProgram} binary")
# or sandboxed-hello.config.env (a symlinkJoin like the original package, "Useful for GUI apps.")
```

## landrun

- Source: <https://github.com/Zouuup/landrun>; version 0.2.0, released 2026-11-21 (upstream) and
  also the nixpkgs version on 2026-12-04; MIT licence.
- Uses only the Landlock LSM (Linux Security Module): no namespaces, no root.
- Kernel requirements, from the landrun README: 5.13 or later for filesystem rules, 6.7 or later
  for TCP rules, 7.2 or later for UDP rules (Landlock ABI, application binary interface, v10).
- If an explicit option cannot be enforced, landrun refuses to run, unless `--best-effort` is
  passed: then it skips explicit options it cannot enforce with a warning and, without Landlock,
  runs unsandboxed. Never pass `--best-effort` for a sandbox that must hold. If a default
  restriction is missing, it only warns and runs.
- It restricts access; it does not hide the filesystem. So a denied path stays visible, and
  access to it fails (inference).

Example from the landrun README: `landrun --rox /usr/ --ro /lib,/lib64 /usr/bin/bash`
(`--rox`: read and execute, `--ro`: read only). Network, from the same README: without paths,
network rules or an `--unrestricted-*` flag, landrun "denies all access the running kernel can
restrict"; on ABI v10 kernels UDP, DNS included, is denied unless allowed. `--connect-tcp <port>`
and `--bind-tcp <port>` allow TCP ports (Landlock ABI v4), `--connect-udp` and `--bind-udp` UDP
ports (ABI v10), and `--unrestricted-network` allows "unrestricted network access". The README
uses FHS (Filesystem Hierarchy Standard) paths such as `/usr` and `/lib64`; no verified NixOS
example here, see the landrun README.

## microvm.nix

- Source: <https://github.com/microvm-nix/microvm.nix>, licence MIT, last push 2026-12-01, no
  releases.
- Runs a NixOS guest as a virtual machine under qemu, cloud-hypervisor, firecracker, crosvm,
  kvmtool and other hypervisors.
- Hosts: NixOS or another Linux; macOS through vfkit (a command-line tool that starts VMs through
  the macOS Virtualization framework, as nixpkgs describes it). It is the only tool in this skill
  that runs on a macOS host.
- Pitfalls: the guest has a fixed amount of RAM (512 megabytes by default), and the limits
  of 9p and virtiofs shares depend on the hypervisor.

Quick start, per the README (its registry alias `microvm` replaced by the full URL):
`nix flake init -t github:microvm-nix/microvm.nix`, then `nix run .#my-microvm`. This quick start
was not checked on macOS. The option for the vfkit hypervisor and the Linux builder the guest
needs are not covered here: the README names vfkit, but neither the option that selects it nor a
builder; see the handbook it links (<https://microvm-nix.github.io/microvm.nix/>, not read).

## firejail

- Version 0.9.82.2, released 2026-11-03 (GitHub release of netblue30/firejail) and also the
  nixpkgs version on 2026-12-04.
- NixOS options (checked with `+nix-query` on 2026-12-04): `programs.firejail.enable` and
  `programs.firejail.wrappedBinaries.<name>`, with `executable` and `profile`.
- The NixOS module installs firejail as a setuid-root wrapper
  (`security.wrappers.firejail` with `setuid = true` and `owner = "root"`;
  `<nixpkgs>/nixos/modules/programs/firejail.nix` lines 113-115, where `<nixpkgs>` is the root
  of the nixpkgs source, read on 2026-12-04). That is why the decision table
  in `SKILL.md` says to avoid it: a flaw in a setuid-root program can give root (inference).
  Specific CVEs were not looked up.
- NixOS only, as a module.

## bubblewrap (`bwrap`) directly

- Version 0.13.1, released 2026-10-14 (upstream) and also the nixpkgs version on 2026-12-04.
- Uses unprivileged namespaces, with optional seccomp.
- On Ubuntu 24.04 and later, `kernel.apparmor_restrict_unprivileged_userns` blocks unprivileged
  user namespaces
  (<https://discourse.ubuntu.com/t/understanding-apparmor-user-namespace-restriction/58007>, read
  on 2026-12-04; it says "an imperfect protection remains better than no protection at all").
  That this breaks a `bwrap` from the Nix store is an inference, not verified.
- jail.nix and nixpak generate `bwrap` command lines.
- The offline man pages of `+devdocs` (the CLI of skill `devdocs`) have no bwrap(1) page;
  `man bwrap` on a Linux host serves instead.

Example from the bubblewrap README (<https://github.com/containers/bubblewrap>, section "Usage",
read on 2026-12-04), which the README calls "an incomplete example, but useful for purposes of
illustration". It starts a shell that reuses the host's `/usr`:

```
bwrap \
    --ro-bind /usr /usr \
    --symlink usr/lib64 /lib64 \
    --proc /proc \
    --dev /dev \
    --unshare-pid \
    --new-session \
    bash
```

The README assumes an FHS layout. On NixOS, programs live under `/nix/store`, so the bound paths
differ (inference, not tested); no verified NixOS example here. A built jail.nix jail's
`result/bin/<jail name>` is a shell script that holds the `bwrap` command line jail.nix generates
(read from `<jail.nix>/lib/jail.nix`; not run).

## `buildFHSEnv` is no sandbox

The nixpkgs manual says `buildFHSEnv` "provides no security-relevant separation from the host
system", and every `unshare*` flag defaults to false
(<https://github.com/NixOS/nixpkgs/blob/master/doc/build-helpers/special/fhs-environments.section.md>).
It builds an FHS file layout for programs that expect one; it does not isolate them.

## Origin, rationale, limits

Origin: requested on 2026-12-04 by the maintainer of the nix-darwin repository that ships this
skill (no written record); the sources linked above.
Rationale: "avoid firejail" follows from the setuid-root wrapper; "`buildFHSEnv` is no sandbox"
quotes the nixpkgs manual, so that nobody takes its namespaces for isolation.
Limits: maintenance states and versions are those of 2026-12-04. The Ubuntu inference and firejail
CVEs are not verified. No tool in this file was run for it.
