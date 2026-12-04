# Containers: NixOS containers, nspawn, Quadlet, oci-containers

This file covers whole-system containers: NixOS containers on systemd-nspawn. It also covers OCI
(Open Container Initiative) containers run by Podman (Quadlet through Home Manager or quadlet-nix, and `virtualisation.oci-containers`),
with the prerequisites for rootless Podman. Verified on 2026-12-04. podman 6.2.1 was released on
2026-11-24 (GitHub release `v6.2.1` of containers/podman, read with `gh api` on 2026-12-04) and is
the version in nixpkgs on 2026-12-04 (`+nix-query info podman`). Option names marked "(V)" were
checked with `+nix-query info <name> --type option` (add `--source home-manager` for Home Manager)
on that day. `+nix-query` is the CLI of skill `nixos`; without it, search.nixos.org, the Home
Manager option search and `man configuration.nix` serve the same purpose.

## NixOS containers and systemd-nspawn

A NixOS container runs a whole NixOS system in separate mount, PID (process ID), IPC (inter-process
communication) and UTS (host and domain name) namespaces, and
optionally a separate network namespace. It shares the host's `/nix/store`. It needs root and
works on NixOS only. Declarative containers are rebuilt together with the host.

### Options

| Option | Type and default | Notes |
|---|---|---|
| `containers.<name>.config` (V) | a NixOS configuration | the container's system |
| `containers.<name>.privateUsers` (V) | int, or `"no"`, `"identity"`, `"pick"`; default `"no"` | `"no"` means no user namespace (see below) |
| `containers.<name>.privateNetwork` (V) | bool, default `false` | `false` shares the host's network interfaces |
| `containers.<name>.hostAddress` (V) | string or null, default `null` | IPv4 address of the host side |
| `containers.<name>.localAddress` (V) | string or null | IPv4 address inside the container |
| `containers.<name>.forwardPorts` (V) | list of submodules | host-to-container port forwards; protocol defaults to TCP |
| `containers.<name>.bindMounts` (V) | attrset, default `{ }` | extra host directories in the container |
| `containers.<name>.ephemeral` (V) | bool | empty root filesystem at each boot |
| `containers.<name>.tmpfs` (V) | list of strings | tmpfs mounts, in the syntax of nspawn's `--tmpfs` |
| `containers.<name>.autoStart` (V) | bool, default `false` | start at boot |
| `containers.<name>.flake` (V) | string or null, default `null` | flake URI of the container's configuration |
| `containers.<name>.additionalCapabilities` (V) | list, default `[ ]` | extra capabilities |
| `containers.<name>.allowedDevices` (V) | list, default `[ ]` | device nodes the container may use |
| `containers.<name>.extraFlags` (V) | list, default `[ ]` | raw `systemd-nspawn` flags |
| `boot.enableContainers` (V) | default `config.containers != { }` | needed for imperative containers |
| `boot.isNspawnContainer` (V) | bool | set inside an nspawn container |
| `systemd.nspawn.<name>.settings` (V) | attrset | `.nspawn` files for plain nspawn machines |

Untrusted code requires `privateUsers = "pick"` and `privateNetwork = true`.

### How to isolate an untrusted container

The options go into `containers.<name>` of the host's NixOS configuration (`configuration.nix` in
the NixOS manual's section "Declarative Container Specification",
<https://github.com/NixOS/nixpkgs/blob/master/nixos/doc/manual/administration/declarative-containers.section.md>,
read on 2026-12-04).

1. Set `containers.<name>.privateUsers = "pick"`, so that the container's root runs in a user
   namespace.
2. Set `containers.<name>.privateNetwork = true`, so that the container cannot use the host's
   interfaces.
3. Give the container its network with `hostAddress` and `localAddress` and, for services the
   host must reach, `forwardPorts`. The manual's example sets `hostAddress = "192.168.100.10";` and
   `localAddress = "192.168.100.11";`, which gives the container a virtual Ethernet interface
   hooked up to one on the host.
4. Only if the container must reach the outside network: by default it cannot. The manual's
   section "Container Networking"
   (<https://github.com/NixOS/nixpkgs/blob/master/nixos/doc/manual/administration/container-networking.section.md>,
   read on 2026-12-04) sets up NAT on the host; replace `eth0` with the external interface.
   `ve-+` matches all container interfaces. The three options were checked with `+nix-query` on
   2026-12-04.

```nix
networking.nat.enable = true;
networking.nat.internalInterfaces = [ "ve-+" ];
networking.nat.externalInterface = "eth0";
```

5. If the container has `bindMounts`, set (or keep) `isReadOnly = true` on each of them: `true` is
   the default of `containers.<name>.bindMounts.<name>.isReadOnly` (`+nix-query`, 2026-12-04), so
   never set it to `false` for untrusted code. Bound files show up as `nobody` inside (see
   "Bind mounts under a user namespace").
6. Apply the configuration as root with `nixos-rebuild switch`, then start the container with
   `systemctl start container@<name>` as root; `autoStart = true` starts it at boot. Print both
   commands for the user if your instructions forbid running sudo (the nix-darwin repository's
   `AGENTS.md` does, hard rule 1; see [jail-nix.md](jail-nix.md), section "In the nix-darwin
   repository that ships this skill", for how to tell whether you are in it). In the nix-darwin
   repository the host is not applied with `nixos-rebuild` but with
   `just nixos-deploy p-ion-berlin-xs56r6`: put the options into a new aspect file
   `modules/<name>.nix` that exports `flake.modules.nixos.<name>`, stage it with `git add -N`
   (`AGENTS.md`, hard rule 2), add it to the NixOS `imports` list of
   `modules/hosts/p-ion-berlin-xs56r6.nix` (about line 14), build as in [jail-nix.md](jail-nix.md),
   section "How to add a jail in this repository", step 5, and print the deploy command for the
   user. Re-read the host file and the `justfile` for the exact
   lines and recipe names. Source: the manual says `nixos-rebuild switch` builds
   the container and names `systemctl start container@<name>` to start and stop a declarative
   container.
7. To check that the user namespace is in effect: no verified check here.

### Bind mounts under a user namespace

systemd-nspawn(1) for systemd 262 (section `--bind=`, read online on 2026-12-04) says that with
`--private-users`, bind-mounted files "continue to be owned by the relevant host users and
groups, which do not exist in the container", so they show up as `nobody` (UID 65534). It
recommends read-only binds (`--bind-ro=`) or the `idmap` mount option. That
`containers.<name>.bindMounts` passes such nspawn options is an inference, not verified.

### Why the defaults are not a boundary

- NixOS manual: "NixOS containers are not perfectly isolated from the host system ... a user with
  root access to the container can do things that affect the host"
  (<https://github.com/NixOS/nixpkgs/blob/master/nixos/doc/manual/administration/containers.chapter.md>).
- systemd-nspawn(1): the sandbox "can easily be circumvented from within the container if user
  namespaces are not used ... untrusted code must always be run in a user namespace"
  (<https://www.freedesktop.org/software/systemd/man/latest/systemd-nspawn.html>).
- nspawn runs unprivileged only with `--image=` or a directory owned by the "foreign" UID (user
  ID) range, and with `--private-network` or `--network-veth` networking. NixOS containers do not
  use that mode. Source: systemd-nspawn(1) for systemd 262, section "Unprivileged Operation",
  read online on 2026-12-04; the page names the "foreign" UID range but gives no numbers. The
  offline copy of `+devdocs` (systemd 257~devel; `+devdocs` is the CLI of skill `devdocs`)
  still says directory-based containers are not supported without privileges.

### Imperative containers

`nixos-container` creates and starts containers at run time. It needs `boot.enableContainers`.
Only root on the host can use `nixos-container root-login`.

### State of a rewrite

NixOS RFC (request for comments) 108 proposed a new container module; its nixpkgs pull request
<https://github.com/NixOS/nixpkgs/pull/216025> was closed without a
merge (last update 2026-10-26). An external alternative is python-nixos-nspawn
(<https://m1cr0man.github.io/python-nixos-nspawn/>); its maintenance state was not verified.

## Podman Quadlet

Quadlet turns unit files into systemd services that run Podman containers.

- Unit types (podman-systemd.unit(5)): `.container`, `.pod`, `.kube`, `.network`, `.volume`,
  `.build`, `.image`, `.artifact`.
- Rootless unit files go under `~/.config/containers/systemd/` or
  `/etc/containers/systemd/users/${UID}`.
- `User=`, `Group=` and `DynamicUser=` in a Quadlet file do not make it rootless.
- Nix does not build the image; Podman pulls or builds it.

### Rootless through Home Manager

Home Manager's `services.podman` module writes rootless Quadlets for the Home Manager user it is
imported for; the containers are rootless only if that user is not root; the module does not
check this (inference from its source). In
the nix-darwin repository, `modules/hosts/p-ion-berlin-xs56r6.nix` configures Home Manager only
for root; creating a non-root user with its own `home-manager.users.<name>` there is not covered
here. It works on Linux only. It
needs the user's sub-ID ranges and linger: on NixOS see "Rootless prerequisites on NixOS",
elsewhere "On other distributions".

| Option | Description from the module |
|---|---|
| `services.podman.enable` (V) | enables Podman |
| `services.podman.containers` (V) | "Defines Podman container quadlet configurations" |
| `services.podman.networks` (V) | network quadlets |
| `services.podman.volumes` (V) | volume quadlets |
| `services.podman.images` (V) | image quadlets |
| `services.podman.builds` (V) | build quadlets |
| `services.podman.machines` (V) | "Declarative podman machine configurations" |
| `services.podman.autoUpdate.enable` (V) | automatic image updates |
| `services.podman.enableTypeChecks` (V) | type checks of the generated files |

`services.podman.pods` does not exist (`+nix-query` returned NOT_FOUND on 2026-12-04), although
Quadlet itself has `.pod` units.

A minimal container entry. The field names `image` (string), `ports`, `volumes` (lists of
strings), `environment` (attrset) and `autoStart` (bool) were checked with `+nix-query info
'services.podman.containers.<name>.<field>' --source home-manager --type option` on 2026-12-04.
The string formats follow `podman run --publish` and `--volume`; that is an inference from the
option descriptions, not checked against the module source.

```nix
services.podman = {
  enable = true;
  containers.web = {
    image = "docker.io/library/nginx:latest";
    ports = [ "8080:80" ];
    volumes = [ "/srv/site:/usr/share/nginx/html:ro" ];
    environment = { TZ = "UTC"; };
    autoStart = true;   # "requires user lingering", says the option description
  };
};
```

Each Quadlet becomes a user unit of the Home Manager user; its name scheme was not read
(`systemctl --user list-units` lists the units; `--user`: "Talk to the service manager of the
calling user", systemctl(1) for systemd 262, read online on 2026-12-04).

### Rootful through quadlet-nix

quadlet-nix (<https://github.com/SEIAROTg/quadlet-nix>, MIT licence, last push 2026-11-01, no releases) is
a flake. `quadlet-nix.nixosModules.quadlet` adds `virtualisation.quadlet.containers`, `.pods`,
`.networks` and more; they run rootful unless `rootlessConfig.uid` is set (README recipe
"Rootless containers (in system systemd)", which says it is "Not officially supported by Podman").
The input and the module import, as the README's recipe "Rootful
containers" shows them in `flake.nix` (read on 2026-12-04):

```nix
inputs.quadlet-nix.url = "github:SEIAROTg/quadlet-nix";
```

```nix
nixosConfigurations.machine = nixpkgs.lib.nixosSystem {
    system = "x86_64-linux";
    modules = [
        ./configuration.nix
        quadlet-nix.nixosModules.quadlet
    ];
};
```

The README writes the input inside an `inputs = { ... }` block next to `nixpkgs` and sets no
`inputs.nixpkgs.follows` for it; whether that is safe was not checked.

A minimal rootful container, shortened from the README's `configuration.nix` of the same recipe
(from the README, option names not verified):

```nix
virtualisation.quadlet.containers.nginx.containerConfig.image = "docker.io/library/nginx:latest";
```

The README says their status stays reachable through `systemctl status <service name>`, where
`<service name>` is the name in `virtualisation.quadlet.containers.<container name>`. Its recipe
"Rootless containers (via Home Manager)" has three parts: the NixOS configuration imports
`quadlet-nix.nixosModules.quadlet` and sets `virtualisation.quadlet.enable = true` ("to enable
podman & podman systemd generator"); the NixOS user gets `linger = true` and
`autoSubUidGidRange = true`; and that user's `home-manager.users.<name>` imports
`inputs.quadlet-nix.homeManagerModules.quadlet`. These quadlet-nix option names come from its
README (<https://github.com/SEIAROTg/quadlet-nix>) and were not checked against its module
source. Whether its Home Manager module works outside NixOS was not verified either: its
documented rootless setup sets `linger` and `autoSubUidGidRange` as NixOS user options.

`virtualisation.quadlet` is not a nixpkgs option (`+nix-query` returned NOT_FOUND on 2026-12-04).
It exists only with the quadlet-nix module imported.

### `virtualisation.oci-containers` (not Quadlet)

This NixOS module generates `systemd.services.<backend>-<name>` units, not Quadlet files.

| Option | Default |
|---|---|
| `virtualisation.oci-containers.backend` (V) | `"podman"`; or `"docker"` |
| `virtualisation.oci-containers.containers.<name>.podman.user` (V) | `"root"` |
| `virtualisation.oci-containers.containers.<name>.podman.sdnotify` (V) | `"conmon"` (conmon: "OCI container runtime monitor", its nixpkgs description; the Podman documents read for this file do not describe it); or `"healthy"`, `"container"` |

- With `podman.user` set to another user, the module warns when that user has no linger.
- `sdnotify = "healthy"` needs a static UID for the user.
- `virtualisation.podman.enable` (V) enables Podman on NixOS.

## Rootless prerequisites on NixOS

Rootless Podman on NixOS needs, for the user who runs it, at least:

- subordinate UID and GID (group ID) ranges: `users.users.<name>.autoSubUidGidRange` (V, a range of 65536)
  or `users.users.<name>.subUidRanges` (V) and `users.users.<name>.subGidRanges` (V);
- linger, so that user units start without a login: `users.users.<name>.linger = true` (V; the
  option is `null or boolean`, default `null`).

Whether more is needed on NixOS (the setuid `newuidmap` and `newgidmap` wrappers, pasta,
`virtualisation.podman.enable`) was not verified.

## On other distributions

To run the Home Manager Quadlets rootless on a Linux distribution other than NixOS. Steps 1 and 2
follow the Podman rootless tutorial
(<https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md>, read on
2026-12-04). Whether to install Podman itself from the distribution or from Nix is not covered
here.

1. As root, add sub-ID ranges for the user to `/etc/subuid` and `/etc/subgid`, for example with
   the tutorial's `usermod --add-subuids 100000-165535 --add-subgids 100000-165535 <user>`. The
   `shadow-utils` or `newuid` package provides these files, depending on the distribution.
2. As root, install the distribution's shadow package for the executables `newuidmap` and
   `newgidmap`, which Podman uses to map the ranges, and the `passt` package for pasta (a
   user-mode networking tool for unprivileged network namespaces), which rootless networking
   needs. The tutorial names no package and no setuid bit or file capability for `newuidmap` and
   `newgidmap`; that they come from the shadow package as setuid or file-capability executables
   is an inference, not verified. Whether a Nix-built Podman finds them was not tested.
3. As root, run `loginctl enable-linger <user>` if the units must start without a login (not in
   the Podman tutorial).
4. As the user, apply the Home Manager configuration and list the units with
   `systemctl --user list-units`.

## Origin, rationale, limits

Origin: requested on 2026-12-04 by the maintainer of the nix-darwin repository that ships this
skill (no written record); the quoted manual pages, READMEs and
the Podman rootless tutorial; option checks with `+nix-query` on 2026-12-04.
Rationale: `privateUsers = "pick"` puts the container's root in a user namespace. Both the NixOS
manual and systemd-nspawn(1) require that for untrusted code. `privateNetwork = true` stops the
container from using the host's interfaces. Linger and sub-ID ranges are what rootless units need
to start at all.
Limits: NixOS only, except Home Manager's `services.podman` (any Linux) and the section "On other
distributions". quadlet-nix option names, quadlet-nix outside NixOS and without `follows`,
python-nixos-nspawn's maintenance, the string formats and unit names of the Home Manager example,
the source of `newuidmap` and `newgidmap`, and the nspawn options behind `bindMounts` are not
verified. No step in this file was run.
