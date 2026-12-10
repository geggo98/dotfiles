{ ... }:
{
  # Origin: user request of 2026-12-09.
  # Why: the client picks the first key-exchange method in its own list that the server
  # offers. Apple's ssh already puts mlkem768x25519-sha256 first (measured with
  # `ssh -G localhost`, OpenSSH 10.5p1), so this pins today's behaviour against a later
  # change in macOS or OpenSSH defaults. The `^` prefix puts these methods first and keeps
  # the remaining defaults as fallback; a plain list would replace them.
  # Limits: needs OpenSSH 9.9 or later (ML-KEM and the unsuffixed sntrup761 name). A
  # `KexAlgorithms` line in ~/.ssh/config wins over this file, because ssh keeps the first
  # value it reads and reads the user file first. The file is system-wide, so it also
  # covers root and the nix-daemon (remote builders, cache push).
  flake.modules.darwin.ssh-pq-kex = _: {
    environment.etc."ssh/ssh_config.d/090-pq-kex.conf".text = ''
      KexAlgorithms ^mlkem768x25519-sha256,sntrup761x25519-sha512,sntrup761x25519-sha512@openssh.com
    '';
  };
}
