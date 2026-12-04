# jail.nix

This file covers the jail.nix library: its flake input, its API, the permissions every jail gets,
and how to add it to a flake. Verified on 2026-12-04 by reading a clone of the source at
commit `7cd53ac` (2026-09-08, licence GNU General Public License 3.0). Nobody ran a jail on
Linux for this file. The combinators themselves are listed in
[jail-nix-combinators.md](jail-nix-combinators.md). A path written as `<jail.nix>/...` is relative
to the root of the jail.nix source.

Sources:

- Repository: <https://git.sr.ht/~alexdavid/jail.nix>; mirror: <https://codeberg.org/alexdavid/jail.nix>.
  sr.ht returned HTTP 502 once on 2026-12-04; a later clone worked.
- Documentation: <https://alexdav.id/projects/jail-nix/>. The directory
  `<jail.nix>/website/static-docs` holds only two Markdown files, `index.md` and
  `advanced-configuration.md`; both
  link a `combinators.md` that is not in the tree.

## What it is

jail.nix wraps an executable in a shell script that starts it under bubblewrap (`bwrap`). You
describe the permissions as a list of combinators. The flake has no inputs and exports only `lib`:
there is no NixOS or Home Manager module. It runs on any Linux with Nix and unprivileged user
namespaces (see the Ubuntu trap in `SKILL.md`).

## Input and init

```nix
inputs.jail-nix.url = "sourcehut:~alexdavid/jail.nix";
```

```nix
jail = jail-nix.lib.init pkgs;
```

The flake declares no inputs, so it needs no `follows`.

## Basic pattern

Shortened from the README file of jail.nix (comments reworded):

```nix
jail "my-jail" untrusted-package (with jail.combinators; [
  network
  gui
  gpu
  (readonly "/var/log/journal")
  # noescape due to `~` - all arguments are shell escaped by default
  (rw-bind (noescape "~/foo") "/bar")
])
```

- `jail name exe permissions` returns a derivation built with `writeShellApplication`.
- `exe` is a derivation (jail.nix calls `lib.getExe` on it, so it needs `meta.mainProgram` or a
  matching binary name) or a string with the path of one executable (escaped as a single word by
  `<jail.nix>/lib/jail.nix` line 35, so it cannot carry arguments).
- `permissions` is a list, or a function from the combinators to a list
  (`(c: with c; [ network ])`, shown in `<jail.nix>/website/static-docs/advanced-configuration.md`).
- The jailed derivation forwards the `man` output and the `shellPath` and `override` attributes of
  `exe` where they exist (`<jail.nix>/lib/jail.nix` lines 121-130).
- Every argument is shell-escaped. Wrap a string in `noescape` when the shell must expand it, such
  as `~` or `$VAR`.

## Default permissions

`<jail.nix>/lib/base-permissions.nix` gives every jail three combinators:

| Combinator | Effect |
|---|---|
| `base` | `--proc /proc`, `--dev /dev`, `--tmpfs /tmp`, `--tmpfs ~`, `/bin/sh` from bash; `PATH` holds `/bin` and the `bin` directory of coreutils; `--clearenv`, then requires and forwards `LANG`, `HOME` and `TERM` (`fwd-env`): the wrapper exits non-zero if one is unset |
| `bind-nix-store-runtime-closure` | binds the runtime closure of the jailed program read-only, not all of `/nix/store` |
| `fake-passwd` | binds a generated `/etc/passwd` and `/etc/group` (root and the calling user) |

The website warns about the minimal default. Quote: "By default, the wrapped program runs with
very few permissions and to get it to even work you will need to define what you want it to have
access to here."

Some combinator files set `includedInBasePermissions = true`, but no code in `<jail.nix>/lib/`
reads that attribute (only the website build, `<jail.nix>/website/flake.nix`, uses it to group
the docs).
Only `base-permissions.nix` decides the base set.

## Per-jail defaults

`<jail.nix>/lib/jail.nix` sets, for every jail:

- `--new-session` (turn off with `no-new-session`);
- `--die-with-parent` (turn off with `no-die-with-parent`);
- hostname `jail`, which takes effect only when the jail uses `network`: `network` emits
  `--hostname`, and `set-hostname` only stores a new name, so it must come before `network`
  (`<jail.nix>/lib/jail.nix` line 40, `<jail.nix>/lib/combinators/network.nix` and
  `<jail.nix>/lib/combinators/set-hostname.nix`);
- `--unshare-` for the namespaces `user`, `ipc`, `pid`, `net`, `uts` and `cgroup`, except a
  namespace that `share-ns` names;
- no seccomp filter: `add-seccomp` is the only way to add one.

`reset` drops every earlier permission, including the three base ones.

## `extend` and `mkOverlay`

`jail-nix.lib.extend` is the full constructor. It takes:

```nix
jail = jail-nix.lib.extend {
  inherit pkgs;
  # optional; a function from the built-in combinators to an attrset
  # (an attrset alone fails: lib/jail.nix line 13 calls it)
  additionalCombinators = builtin: with builtin; {
    my-permission = compose [ (readonly "/foo") (readonly "/bar") ];
  };
  basePermissions = c: with c; [ base bind-nix-store-runtime-closure fake-passwd ];  # optional
  bubblewrapPackage = pkgs.bubblewrap;               # optional, this is the default
  suppressExperimentalWarnings = false;              # optional, see below
};
```

- `additionalCombinators` adds combinators under `jail.combinators` and in permission lists.
- `basePermissions` replaces the base set. The example in
  `<jail.nix>/website/static-docs/advanced-configuration.md` swaps
  `bind-nix-store-runtime-closure` for `(readonly "/nix/store")`, which exposes the whole store.
- `suppressExperimentalWarnings` silences the evaluation warning of the experimental combinators
  (`overlay-ro`, `overlay-rw`, `overlay-tmp`).

`jail-nix.lib.mkOverlay` replaces packages in a package set with jailed versions:

```nix
jailOverlay = final: prev: jail-nix.lib.mkOverlay {
  inherit final prev;
  packages = c: with c; {
    nodejs = [ network ];
    firefox = [ network gui gpu ];
  };
};
```

Each listed package becomes its jailed version, with the attributes `jailed` and `unjailed`.
`mkOverlay` forwards only `additionalCombinators`, `basePermissions` and `bubblewrapPackage`; it
does not forward `suppressExperimentalWarnings` (read in `<jail.nix>/lib/default.nix`).

## Adding jail.nix to a flake

1. Add the input to `flake.nix` (see "Input and init"). jail.nix has no releases, so to fix a
   reviewed commit, pin it in the URL: `"sourcehut:~alexdavid/jail.nix?rev=<commit>"`.
2. Run `nix flake lock`. It adds the missing lock entry and leaves existing entries unchanged
   (`nix flake lock --help`, read on 2026-12-04).
3. In a flake inside a git repository, run `git add -N <file>` for every new file: flakes ignore
   untracked files.
4. Call `jail-nix.lib.init pkgs` where the flake builds packages for a Linux `pkgs`, and put the
   jailed derivation where the flake lists its packages. A minimal flake output:

```nix
outputs = { nixpkgs, jail-nix, ... }:
  let
    pkgs = nixpkgs.legacyPackages.x86_64-linux;
    jail = jail-nix.lib.init pkgs;
  in
  {
    packages.x86_64-linux.some-tool-jailed =
      jail "some-tool" pkgs.some-tool (c: with c; [ network mount-cwd ]);
  };
```

In a NixOS or Home Manager module, call `inputs.jail-nix.lib.init pkgs` and add the result to
`environment.systemPackages` or `home.packages`. Pass `inputs` with
`specialArgs = { inherit inputs; };` to `nixosSystem` (NixOS), with `home-manager.extraSpecialArgs` or
`homeManagerConfiguration { extraSpecialArgs = ...; }` (Home Manager), or from the flake-parts
module arguments (example below).

### In the nix-darwin repository that ships this skill

This subsection applies only in the nix-darwin repository from which this skill is installed. You
are in it when the path `modules/ai/_files/skills/linux-sandbox/SKILL.md`, relative to the
repository root, exists.

#### Facts of that repository

Each fact names its locator:

- It follows the Dendritic Pattern (skill `dendritic-nix`). An aspect is one flake-parts module per
  feature that exports `flake.modules.<class>.<name>`, with `<class>` one of `nixos`, `darwin` and
  `homeManager`. Every file in `modules/` is such a module, and values are shared through `let`
  bindings and `config.flake.modules`, never through `specialArgs`. `modules/agent-browser.nix`
  (line 16) and `modules/nixos-secrets.nix` (line 12) are aspect modules that take
  `{ inputs, lib, ... }:`.
- Its only Linux host is the NixOS host in `modules/hosts/p-ion-berlin-xs56r6.nix` (see
  `docs/ionos-vps.md`). That file has two `imports` lists: the NixOS module list (line 14) and
  `home-manager.users.root.imports` (lines 63-72, the list that holds `homeManager.neovim-server`).
  All other hosts are macOS, where a jail cannot run.
- `just update` and `just update-input` cannot update a `sourcehut:` input. In
  `scripts/supply-chain.py`, a `tarball` input is resolved through FlakeHub when its URL is a
  FlakeHub URL and is otherwise reported as UNSUPPORTED (lines 869-873); after that branch, every
  input whose `original.type` is not `github` is reported as UNSUPPORTED, "no date in flake.lock",
  and skipped (line 924). A `sourcehut:` input takes the second path.
- `just nixos-build` builds through the Docker Linux builder (variable `LINUX_BUILDER` in the
  `justfile`, line 1254). `docs/ionos-vps.md` (line 109): "A bare Mac cannot build this host. A
  Mac with the Docker Linux builder can".

#### How to add a jail in this repository

1. The agent adds the input to `flake.nix` with
   `?rev=7cd53acef3ad51b9c775be759f5643f8d3bcf6eb`, the commit this skill was checked against
   (commit date 2026-09-08). It checks the commit date against the flake-input cooldown in
   `docs/supply-chain.md` (5 days by default on 2026-12-04):
   `git clone https://git.sr.ht/~alexdavid/jail.nix "$TMPDIR/jail.nix"`, then
   `git -C "$TMPDIR/jail.nix" log -1 --format=%cI 7cd53acef3ad51b9c775be759f5643f8d3bcf6eb`. The
   commit date must be at least the cooldown in the past; for `7cd53ac` this holds since
   2026-09-13 (its date plus 5 days). To pin a different commit, read its source first, because
   this skill describes only `7cd53ac`.
2. The agent runs `nix flake lock` (it adds only the missing entry), not `just update`, which
   skips `sourcehut:` inputs, and never `nix flake update`.
3. The agent writes the jail and its probe (`SKILL.md`, "How to verify a sandbox", step 1) into
   an aspect module that takes `{ inputs, ... }:`, for example a new file `modules/<tool>-jail.nix`
   that exports `flake.modules.homeManager.<tool>-jail`, and stages the new file with `git add -N`
   (`AGENTS.md`, hard rule 2). The input reaches the module through the flake-parts module
   arguments, not through `specialArgs`:

```nix
# modules/<tool>-jail.nix
{ inputs, ... }:
{
  flake.modules.homeManager.<tool>-jail = { pkgs, ... }:
    let
      jail = inputs.jail-nix.lib.init pkgs;
    in
    {
      home.packages = [
        (jail "some-tool" pkgs.some-tool (c: with c; [ network mount-cwd ]))
        (jail "probe" pkgs.bash (c: with c; [ network mount-cwd (add-pkg-deps [ pkgs.curl ]) ]))
      ];
    };
}
```

4. The agent adds `homeManager.<tool>-jail` to `home-manager.users.root.imports` in
   `modules/hosts/p-ion-berlin-xs56r6.nix`. That file binds `homeManager` in its `let`
   (`inherit (config.flake.modules) nixos homeManager;`, line 3). It never adds the module to the
   NixOS `imports` list or to a macOS host.
5. On a Mac, with OrbStack running (`docs/linux-builder.md` runs the builder as an OrbStack
   container), the agent starts the Linux builder with `just linux-builder-up`, checks its state
   with `just linux-builder-status` (both recipes in `docs/linux-builder.md` and the `justfile`),
   evaluates the host with `just nixos-eval p-ion-berlin-xs56r6` and builds with
   `just nixos-build p-ion-berlin-xs56r6 false` (`false`: no push to the binary cache, which
   agents must not do). On a Linux host it
   builds with `nix build .#nixosConfigurations.p-ion-berlin-xs56r6.config.system.build.toplevel`
   (inference, not tested).
6. The agent prints `just nixos-deploy p-ion-berlin-xs56r6` for the user and does not run it
   (`AGENTS.md`, hard rule 1). After the user has deployed, the agent asks the user to run the
   checks of `SKILL.md`, "How to verify a sandbox", on the host as root. If they pass, the agent
   removes the probe from `home.packages`, so that no unused jailed shell stays installed, and
   prints the deploy command again. If a check fails, the agent reports which one and changes the
   combinators, then repeats steps 5 and 6.

## Restrictions of jail.nix

- Linux only; it needs unprivileged user namespaces.
- No seccomp by default.
- `unsafe-x11` may let a program escape the jail (its own doc says so).
- `unsafe-dbus` exposes the whole session bus.
- `gui` bundles audio, Wayland, fonts, dconf and cursor.

## Origin, rationale, limits

Origin: requested on 2026-12-04 by the maintainer of the nix-darwin repository that ships this
skill (no written record); facts read from the source at commit `7cd53ac` and the two website documents on that day.
That `extraSpecialArgs` is both the option `home-manager.extraSpecialArgs` of Home Manager's NixOS
module and an argument of `homeManagerConfiguration`: Home Manager source,
<https://github.com/nix-community/home-manager>, commit `24f2190`, read on 2026-12-04.
The facts of the nix-darwin repository were read in its tree on 2026-12-04; the line numbers of
the host file, the `justfile`, `scripts/supply-chain.py` and `docs/ionos-vps.md` were re-read
later on 2026-12-04.
Rationale: each rule above prevents a silent failure. Wrapping `~` in `noescape` prevents an
unexpanded path. Placing `set-hostname` before `network` prevents an ignored hostname. Pinning
`?rev=` and checking the date by hand replaces the cooldown check that the update recipes skip for
`sourcehut:` inputs; nothing else checks the age of such an input. A `homeManager` module belongs in
`home-manager.users.root.imports`; the NixOS `imports` list takes only `nixos` modules; macOS
hosts cannot run a jail. Sources of the repository steps: step 2: `AGENTS.md` hard rule 3 asks for
`just update`, but that recipe skips `sourcehut:` inputs ("Facts of that repository"), so the
date check of step 1 replaces the cooldown; `nix flake lock --help` (Determinate Nix 3.22.2, Nix
2.35.2, read on 2026-12-04) says "Lock file entries are already up-to-date are not modified";
`nix flake update` silently discards the cooldown of every input (`docs/supply-chain.md`). Step 5:
recipe `build-host` in the `justfile` (it builds only `darwinConfigurations`, hence
`nixos-build`); the trailing `false` skips the push to the signed R2 binary
cache (`docs/nix-cache.md`), which `docs/commands.md` keeps from agents; the Linux-host attribute
is the one the `nixos-build` recipe of the `justfile` builds.
Limits: the API may change after commit `7cd53ac`; there are no releases. Nothing here was run on
Linux. The example module and the flake output are patterns, not tested code. On 2026-12-04,
jail.nix is not an input of the nix-darwin repository; the line numbers above are those of that
day.
