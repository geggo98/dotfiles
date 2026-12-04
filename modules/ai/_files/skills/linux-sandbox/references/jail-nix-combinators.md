# jail.nix combinators

This file lists all 60 combinators of jail.nix, grouped by purpose: one per file in
`<jail.nix>/lib/combinators/`, where `<jail.nix>` is the root of the jail.nix source. Extracted
mechanically on 2026-12-04 from a clone at commit `7cd53ac` (2026-09-08). Eight rows were
checked against the source by hand on 2026-12-04: `network`, `share-ns`, `mount-cwd`, `base`,
`set-hostname`, `add-runtime`, `jail-to-host-channel` and `dbus`, as was the section
"Per-jail defaults" in [jail-nix.md](jail-nix.md). The other 52 rows are unchecked mechanical extraction.
The jail.nix documentation site (<https://alexdav.id/projects/jail-nix/>) links a `combinators.md`
that is not in the source tree, and that published page was not read, so this list was not
compared with it. Setup and API: [jail-nix.md](jail-nix.md).

How to read the tables:

- **Arguments** are what you pass. Many implementations take a trailing `state` argument; jail.nix
  passes it, so it is left out here. "none" means the combinator is used as is (`network`, not
  `(network)`).
- **Flags** are the bwrap arguments or environment variables the combinator adds. "runtime" means
  the wrapper script computes them when it starts, not at build time.
- Every string argument is shell-escaped unless you wrap it in `noescape`.
- Every combinator has a doc string in its file. None is marked experimental except the three
  overlay combinators.

## Filesystem

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `bind-nix-store-runtime-closure` | none | Binds each `/nix/store` path of the jailed program's runtime closure read-only. In the base set. | `--args <fd>` with one `--ro-bind DEP DEP` per store path (built with `exportReferencesGraph`) |
| `bind-pkg` | `path pkg` | Binds a derivation read-only at `path` and adds it to the runtime closure. | `--ro-bind <pkg> <path>` |
| `mount-cwd` | none | Binds the working directory read-write. | `--bind "$PWD" "$PWD"` |
| `persist-home` | `name` | Keeps a home directory across all jails with the same `name`. | runtime `mkdir -p ~/.local/share/jail.nix/home/<name>`; `--bind <that dir> ~` |
| `readonly` | `path` | Binds `path` read-only at the same place; fails if it is missing. | `--ro-bind path path` |
| `readonly-paths-from-var` | `var separator` | Binds read-only each path in the runtime variable `var`, split on `separator`. | runtime `--ro-bind "$P" "$P"` per path, resolved with `realpath` |
| `readonly-runtime-args` | none | Binds read-only every argument of the wrapper that is an existing path. | runtime `--ro-bind "$P" "$P"` per existing `"$@"` item |
| `readwrite` | `path` | Binds `path` read-write at the same place; fails if it is missing. | `--bind path path` |
| `readwrite-runtime-args` | none | Binds read-write every argument of the wrapper that is an existing path. | runtime `--bind "$P" "$P"` per existing `"$@"` item |
| `ro-bind` | `from to` | Binds host path `from` read-only at `to`; fails if `from` is missing. | `--ro-bind <from> <to>` |
| `runtime-deep-ro-bind` | `path` | Binds `path` read-only at runtime, recursing into directories and following symlinks up to depth 5. Its file sets `internal = true`, which no code in `<jail.nix>/lib/` reads. | `--ro-bind P P` for files and sockets; `--symlink <target> <path>` for links; store closures via `nix-store --query --requisites` |
| `rw-bind` | `from to` | Binds host path `from` read-write at `to`; fails if `from` is missing. | `--bind <from> <to>` |
| `tmpfs` | `path` | Mounts a new tmpfs at `path`. | `--tmpfs <path>` |
| `try-readonly` | `path` | Binds `path` read-only if it exists. | `--ro-bind-try path path` |
| `try-readwrite` | `path` | Binds `path` read-write if it exists. | `--bind-try path path` |
| `try-ro-bind` | `from to` | Binds `from` read-only at `to` if `from` exists. | `--ro-bind-try <from> <to>` |
| `try-rw-bind` | `from to` | Binds `from` read-write at `to` if `from` exists. | `--bind-try <from> <to>` |
| `write-text` | `path contents` | Places a read-only text file with `contents` at `path`. | `--ro-bind <store file> <path>` (via `bind-pkg` and `writeText`) |

## Network and namespaces

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `network` | none | Shares the network namespace and exposes DNS, TLS, hostname and time zone configuration. Applies once, however often it is listed. | `--hostname <hostname>`; drops `--unshare-net`; runtime deep `--ro-bind` of `/etc/hosts`, `/etc/nsswitch.conf`, `/etc/resolv.conf`, `/etc/ssl`; `--ro-bind-try /run/systemd/resolve`; `/etc/hostname` via `write-text`; includes `time-zone` |
| `set-hostname` | `hostname` | Sets the hostname that `network` uses. Place it before `network`. Default: `jail`. | none itself; `network` emits `--hostname` |
| `share-ns` | `namespace` | Stops unsharing one namespace: `cgroup`, `ipc`, `net`, `pid`, `user` or `uts`. | omits `--unshare-<namespace>` |

## GUI, audio and devices

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `gui` | none | Bundles `pulse`, `pipewire`, `wayland`, fonts, dconf, cursor and XDG variables. | runtime `mkdir -p ~/.config/dconf`; `--ro-bind ~/.config/dconf`; deep `--ro-bind` of `/etc/fonts`; requires and forwards `XDG_RUNTIME_DIR` and `XDG_DATA_DIRS` (`fwd-env`: the wrapper exits non-zero if one is unset) and binds each `XDG_DATA_DIRS` path read-only; forwards `XCURSOR_THEME`, `XCURSOR_PATH`, `XCURSOR_SIZE` only if set and binds each `XCURSOR_PATH` path read-only |
| `wayland` | none | Exposes the Wayland compositor socket. | env `WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR`, `XDG_SESSION_TYPE`; `--ro-bind "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ...` |
| `xwayland` | none | Runs `xwayland-satellite :42` inside the jail and exposes `wayland`. xwayland-satellite lets X11 programs render to a Wayland compositor (the combinator's doc; nixpkgs describes it as "Xwayland outside your Wayland compositor"). | env `DISPLAY=:42`; the `wayland` flags |
| `pipewire` | none | Exposes the PipeWire socket. | env `XDG_RUNTIME_DIR`; `--bind-try "$XDG_RUNTIME_DIR/pipewire-0" ...`; `--bind-try /run/pipewire /run/pipewire` |
| `pulse` | none | Exposes the PulseAudio socket. | env `XDG_RUNTIME_DIR`, `PULSE_SERVER` (if set); `--bind-try /run/pulse /run/pulse`; `--bind-try "$XDG_RUNTIME_DIR/pulse" ...` |
| `dbus` | `{ own ? [ ], talk ? [ ], see ? [ ], call ? [ ], broadcast ? [ ] }` | Runs one `xdg-dbus-proxy`, itself jailed, with a filter for all `dbus` uses, and points the session bus at it. | `--bind "$PROXIED_DBUS_SOCKET_DIR" ...`; env `DBUS_SESSION_BUS_ADDRESS="unix:path=$PROXIED_DBUS_SOCKET"` |
| `notifications` | none | Short for `dbus { talk = [ "org.freedesktop.Notifications" ]; }`. | as `dbus` |
| `open-urls-in-browser` | none | Forwards `http(s)://` URLs to the host's `$BROWSER`. | env `BROWSER=browserchannel`; a channel from `jail-to-host-channel` |
| `gpu` | none | Exposes PCI GPUs (domain 0000), `/sys/dev/char`, `/run/opengl-driver*` and `/dev/dri`. | runtime `--ro-bind` per GPU directory; `--ro-bind /sys/dev/char`; runtime deep read-only binds of `/run/opengl-driver` and `/run/opengl-driver-32`; `--dev-bind /dev/dri /dev/dri` |
| `camera` | none | Exposes V4L2 video devices. | runtime `--dev-bind "$v" "$v"` per `/dev/video*` |
| `fido-token` | none | Exposes FIDO tokens: devices whose HID report descriptor starts with the bytes `06 d0 f1` (that this is usage page 0xF1D0 is an inference; the source compares only the bytes). The token must be plugged in when the jail starts. | runtime `--bind "$P" "$P"` and `--dev-bind /dev/<hidraw> /dev/<hidraw>` |

The five keys of `dbus` are lists. jail.nix turns each entry into one argument of
xdg-dbus-proxy: `--own=`, `--talk=`, `--see=`, `--call=` or `--broadcast=` followed by the entry,
after `--filter` (`<jail.nix>/lib/combinators/dbus.nix`, lines 80-96). The entries of `own`, `talk`
and `see` are bus names, such as `"org.freedesktop.Notifications"` (used by `notifications`); the doc example also uses a
wildcard, `"org.freedesktop.portal.*"`. The doc says nothing about the format of `call` and
`broadcast` entries. The nixpak README (<https://github.com/nixpak/nixpak>) describes its `dbus.policies` values as
"same usage as --see, --talk, --own". What each level allows is defined by xdg-dbus-proxy
(<https://github.com/flatpak/xdg-dbus-proxy>), whose documentation was not read for this skill.

## Environment and identity

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `base` | none | Minimal environment: proc, dev, tmpfs on `/tmp` and `~`, `/bin/sh` from bash, coreutils, cleared environment. In the base set. | `--proc /proc`, `--dev /dev`, `--tmpfs /tmp`, `--tmpfs ~`, `--ro-bind <bash>/bin/sh /bin/sh`, `--clearenv`; `PATH` holds `/bin` and the `bin` directory of coreutils (`add-path "/bin"`, `add-pkg-deps [ pkgs.coreutils ]`); requires and forwards `LANG`, `HOME` and `TERM` (`fwd-env`): the wrapper exits non-zero if one is unset |
| `fake-passwd` | none | Binds a generated `/etc/passwd` and `/etc/group` with root and the calling user. In the base set. | `--ro-bind .../passwd /etc/passwd`; `--ro-bind .../group /etc/group` (files under `~/.local/share/jail.nix/`) |
| `add-path` | `path` | Prepends `path` to `$PATH`. | env `PATH` |
| `add-pkg-deps` | `pkgsToAdd` (a list) | Adds each package's `bin` to `$PATH` and the package to the runtime closure. | env `PATH`; runtime closure |
| `fwd-env` | `name` | Forwards an environment variable; the wrapper exits non-zero if it is unset. | `--setenv NAME "$NAME"` |
| `try-fwd-env` | `name` | Forwards an environment variable if it is set. | runtime `${name+--setenv name "${name}"}` |
| `set-env` | `name value` | Sets an environment variable; evaluation fails if `name` is not a valid POSIX name. | `--setenv <name> <value>` (value escaped unless `noescape`) |
| `set-argv` | `argv` | Replaces the arguments passed to the jailed program (default `"$@"`). | none |
| `time-zone` | none | Mirrors the host time zone from `/etc/localtime`. | runtime, only if `/etc/localtime` is a symlink: `--ro-bind "$(realpath /etc/localtime)" "$(readlink /etc/localtime)"` and `--symlink "$(readlink /etc/localtime)" /etc/localtime` |

## State and composition helpers

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `compose` | a list of permissions | Combines permissions left to right into one. | none |
| `defer` | a permission | Queues the permission to run after all others. | none |
| `include-once` | `key permission` | Applies the permission only once per `key`. | none |
| `reset` | none | Drops every earlier permission, including the base set. | none |
| `escape` | a string | Shell-escapes a string. Not a permission. | none |
| `noescape` | a string | Marks a string as not to be shell-escaped, so `~` and `$VAR` expand. Not a permission. | none |
| `add-runtime` | `runtime` (shell code) | Runs shell code in the wrapper, outside the jail, before the jail starts. The code may append bwrap arguments to the bash array `RUNTIME_ARGS`, for example `RUNTIME_ARGS+=(--dev-bind "$v" "$v")` (as in `<jail.nix>/lib/combinators/camera.nix`). | none itself; the wrapper declares `RUNTIME_ARGS=()` and passes `"${RUNTIME_ARGS[@]}"` to bwrap (`<jail.nix>/lib/jail.nix` lines 92 and 107) |
| `add-cleanup` | a string of shell code | Runs shell code when the jail exits. | `trap cleanup EXIT` in the wrapper |
| `wrap-entry` | `getWrapper` (a function from string to string) | Replaces the entry point with a bash wrapper that runs inside the jail. | none; the entry becomes a `writeShellApplication` store path |
| `jail-to-host-channel` | `jailTxName hostRxHandler` | Gives the jail a program `jailTxName` that sends its single argument to `hostRxHandler`. `hostRxHandler` is shell script text; it runs outside the jail and receives the argument as `$1`. Only its stdout is relayed back; its stderr goes to the terminal. More than one argument needs an encoding such as JSON. `jailTxName` must be a valid POSIX variable name. | `--ro-bind "$TMP/fifo" /run/j2hc-<name>`; a helper on `PATH` that runs under `flock /run/j2hc.lock` |
| `no-die-with-parent` | none | Omits `--die-with-parent`. | none |
| `no-new-session` | none | Omits `--new-session`. | none |
| `add-seccomp` | `path` (a file or a program that writes a filter) | Passes a cBPF seccomp filter to bwrap. The only way to get seccomp in jail.nix. | `--add-seccomp-fd "$FILTER_FD"` |

cBPF is classic BPF (Berkeley Packet Filter), the program format that `seccomp(2)` loads with
`SECCOMP_SET_MODE_FILTER` (seccomp(2), read with `+devdocs` on 2026-12-04; `+devdocs` is the CLI
of skill `devdocs`, and `man 2 seccomp` serves the same purpose). The jail.nix source says
nothing about the format `add-seccomp` expects beyond "a compiled cBPF program". No tool to
produce such a filter is named here, nor in the jail.nix source.
`SystemCallFilter=` of a systemd unit filters system calls without a cBPF file
([systemd-hardening.md](systemd-hardening.md)).

## Unsafe

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `unsafe-add-raw-args` | `args` (a string) | Appends `args` to the bwrap command line without escaping. | the string itself |
| `unsafe-dbus` | none | Exposes the whole session bus without a filter. | `--ro-bind "$XDG_RUNTIME_DIR/bus" ...`; env `DBUS_SESSION_BUS_ADDRESS` |
| `unsafe-x11` | none | Exposes X11. Its doc says programs may escape the jail. | env `DISPLAY`; `--bind /tmp/.X11-unix /tmp/.X11-unix` |

## Experimental

These emit an evaluation warning unless `suppressExperimentalWarnings = true` is passed to
`jail-nix.lib.extend`.

| Combinator | Arguments | Effect | Flags |
|---|---|---|---|
| `overlay-ro` | `sources dest` | Read-only overlay at `dest` from the list `sources`. | `--overlay-src <src>` per source; `--ro-overlay <dest>` |
| `overlay-rw` | `sources rwSource workdir dest` | Overlay at `dest`; writes persist in `rwSource`, `workdir` is scratch space. | `--overlay-src <src>` per source; `--overlay <rwSource> <workdir> <dest>` |
| `overlay-tmp` | `sources dest` | Overlay at `dest` with a tmpfs upper layer. | `--overlay-src <src>` per source; `--tmp-overlay <dest>` |
