# Agent instructions for example-repo

## Hard rules

1. Never run `sudo` or any other command that needs root. If a step needs root, print the
   exact command for the user and wait for the result.
2. Never change files outside this repository.
3. Ask before you install packages.

## Hosts

- `build-box.example.com`: Debian 12 with systemd, used for experiments. You have a shell on it
  as the unprivileged user `alice`.
