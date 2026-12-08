# Skeleton: zsh/perl One-Liner (List in a File, One Item per Line)

For the typical form "work through a list".
The example writes one file per item. The real work is the child process in the `exec` line
(here `sleep 0.2`, then it writes `ok` into the temporary file).
The output strings are German, as in the measured run.

Run on 2026-12-08 with perl 5.34.1 and macOS 26.6.2, the code block below copied unchanged into a scratch directory,
40 items unless the case says otherwise.
Each interrupt came 1.1 s after the start, while a child was working:

| Case | Exit | Summary or effect |
|---|---|---|
| three arguments | 2 | `usage: run.pl.sh [--status] <liste> <outdir>` |
| normal run | 0 | `40 ok, 0 skip, 0 error, 0 cleanup, 0 übrig — nichts mehr zu tun` |
| second run | 0 | `0 ok, 40 skip, 0 error, 0 cleanup, 0 übrig — nichts mehr zu tun` |
| SIGINT to the process group (as Ctrl-C in a terminal) | 130 | `4 ok, 0 skip, 0 error, 0 cleanup, 36 übrig — abgebrochen`; 4 result files, no `*.tmp.*` |
| SIGTERM to the script only (the child finishes its item, the script then discards it) | 143 | `4 ok, …, 36 übrig — abgebrochen`; 4 result files, no `*.tmp.*` |
| SIGINT to the script only (`kill -INT <pid>`) | 130 | `4 ok, …, 36 übrig — abgebrochen`; 4 result files, no `*.tmp.*` |
| SIGINT to the child only; the child catches it and exits 130 | 130 | `0 ok, …, 40 übrig — abgebrochen`; no result file, no `*.tmp.*` |
| double start, and `--status`, while a run holds the lock | 75, 75 | `läuft bereits: pid=… läuft seit 00:00` |
| restart after the SIGINT to the group | 0 | `36 ok, 4 skip, 0 error, 0 cleanup, 0 übrig — nichts mehr zu tun` |
| third run, then `--status` | 0, 0 | `0 ok, 40 skip, …`; `läuft nicht` |
| `kill -9` of the group, a planted `*.tmp.*` file, restart; the output directory name contains a space | 0 | `36 ok, 4 skip, 0 error, 1 cleanup, 0 übrig — nichts mehr zu tun`; no `*.tmp.*` left |
| 3 items, one work step exits non-zero (its target directory is missing) | 1 | `2 ok, 0 skip, 1 error, 0 cleanup, 0 übrig — der nächste Lauf wiederholt die Fehler`; no result file for that item |
| the same list again | 1 | `0 ok, 2 skip, 1 error, …`; the failed item was tried again |
| list `a`, empty line, `  b c  `, line of spaces, `d` | 0 | `3 ok, …`; result files `a`, `b c`, `d` |

In every interrupted run, the number of result files equals the `ok` count,
and no two results were published less than 0.2 s apart, so no item was published with its work cut short.
For the child-only case, the work step was changed to `trap "exit 130" INT; sleep 5 & wait $!; echo ok > "$1"`,
and the signal went to the child with `kill -INT` on the PID that `pgrep -P <script-pid>` printed.

```zsh
#!/bin/zsh
# usage: run.pl.sh [--status] <liste> <outdir>   (Element = Zeile ohne Leerraum am Rand; <outdir> muss existieren; Ergebnis = <outdir>/<element>)
exec perl -CSDA -Mutf8 -MFcntl=:flock -MFile::Glob=:bsd_glob -MTime::HiRes=time -ne '
BEGIN {
  $status = $ARGV[0] eq "--status" and shift;
  @ARGV == 2 and -r $ARGV[0] and -d $ARGV[1]
    or do { print STDERR "usage: run.pl.sh [--status] <liste> <outdir>\n"; exit 2 };
  $list = $ARGV[0]; $dir = pop @ARGV;
  sub info {                                           # nur Anzeige, nie Grundlage fürs Wiederaufsetzen
    open my $s, "<", "$dir/.run.status"; my ($p) = (<$s> // "") =~ /pid=(\d+)/;
    my $et = $p ? `ps -o etime= -p $p` =~ s/\s//gr : "";
    "pid=" . ($p // "?") . " läuft seit " . ($et || "? (Prozess weg)") }
  open $LK, ">>", "$dir/.run.lock" or die "lock: $!";
  flock $LK, LOCK_EX|LOCK_NB                           # Lock-Probe: gehalten heißt, ein Lauf ist aktiv
    or do { print STDERR "läuft bereits: ", info(), "\n"; exit 75 };   # 75 = EX_TEMPFAIL
  if ($status) { print "läuft nicht\n"; exit 0 }
  $t0 = time;  $N = do { open my $f, "<", $list; grep /\S/, <$f> };   # Leerzeilen zählen nicht
  open my $s, ">", "$dir/.run.status"; print $s "pid=$$ start=@{[scalar localtime $t0]}\n"; close $s;
  $clean = unlink glob "$dir/*.tmp.*";                 # CLEANUP: Reste früherer Abbrüche
  $SIG{$_} = sub { $stop = shift } for qw(INT TERM);   # nur Flag; geprüft vor jedem Element und nach der Arbeit
}
last if $stop;
s/^\s+|\s+$//g; length or next;                        # ein Element je Zeile, Leerzeilen überspringen
$n++; $out = "$dir/$_";
if (-s $out) { $skip++ }                               # SKIP; Größe > 0 ist Platzhalter für die echte Prüfung
else {
  my $tmp = "$out.tmp.$$";
  my $pid = fork // die "fork: $!";                    # fork+waitpid, nicht system: system ignoriert INT im Elternprozess
  $pid or exec("sh", "-c", q{sleep 0.2 && echo ok > "$1"}, "work", $tmp, $_) or exit 127;   # <- die eigentliche Arbeit: $1 = Temp-Datei, $2 = Element
  waitpid $pid, 0;  my $rc = $?;
  $stop ||= {2 => "INT", 15 => "TERM"}->{$rc & 127 || ($rc >> 8) - 128};   # Kind starb an INT/TERM oder endete mit 130/143
  if ($stop) { unlink $tmp; $n--; last }               # Abbruch: laufendes Element verwerfen, gilt als nicht erledigt
  if ($rc == 0 and -s $tmp and rename $tmp, $out) { $ok++ }   # Größe > 0: Platzhalter für die echte Prüfung
  else { unlink $tmp; $err++ }
}
if (time - ($last // 0) >= 1 or $n == $N) {            # gedrosselt, Zeilen statt \r
  $last = time; $el = $last - $t0;
  $rate = $ok / $el;                                   # nur echte Arbeit, SKIPs zählen nicht
  $eta = $rate > 0 ? sprintf "%.0fs", ($N - $n) / $rate : "?";
  printf STDERR "%d/%d  %.1f/s  ETA %s  elapsed %ds\n", $n, $N, $rate, $eta, $el;
}
END {
  return if $? or !defined $N;                        # bei die/Fehlstart den Exit-Code nicht überschreiben
  printf STDERR "%d ok, %d skip, %d error, %d cleanup, %d übrig — %s\n", $ok//0, $skip//0, $err//0, $clean, $N-($n//0),
    $stop ? "abgebrochen" : $err ? "der nächste Lauf wiederholt die Fehler" : "nichts mehr zu tun";
  $? = $stop ? 128 + ($stop eq "INT" ? 2 : 15) : $err ? 1 : 0;
}' -- "$@"
```

## Traps

Each trap below broke an earlier version of this skeleton.
The version before 2026-12-08 (`sleep 0.2` in the perl process, then write and `rename`) failed the check of the interrupted runs above
(no two results less than 0.2 s apart):
the signal ended `sleep` early, the item was published anyway,
and two results came 0.07 to 0.09 s apart.

- **`system` for the work step:** while it waits, perl's `system` ignores SIGINT in the parent.
  A `kill -INT <pid>` of the script was lost, and the run went on to `40 ok` with exit 0 (measured 2026-12-08).
  Hence `fork`, `exec` and `waitpid`: the parent keeps its handler, and `waitpid` waits on after the handler has run.
- **Publishing after an interrupted work step:** a signal ends perl's `sleep` early (`waitpid` restarts),
  and the code after it still runs. Hence the check of `$stop` after the work and before `rename`.
  If only the child got the signal, its exit status (`$rc & 127`) sets the flag.
- **`open(my $o, …) && print $o …` in one expression**, if the work step writes the file in perl itself:
  `my $o` is visible only in the *next* statement.
  Error: `Can't use an undefined value as a symbol reference`. Write `open`, `print` and `close` as three statements.
- **Reading `@ARGV` in `BEGIN` without removing the directory:** `-n` then also reads the directory as an input file.
  Hence `pop @ARGV`.
- **Setting `$?` in `END` unconditionally:** it overwrites the exit code of a `die` with 0,
  a total failure that looks like success. Hence `return if $?`.
- **`"$@"` without `--` after the perl code:** perl reads `--status` as its own switch
  (`Unrecognized switch: --status`, exit 29, measured 2026-12-08). Hence `-- "$@"`.
- **perl's core `glob` splits its pattern at spaces:** for an output directory `kill 9`, `glob "$dir/*.tmp.*"`
  returned `…/kill` instead of the leftover, so nothing was cleaned up (measured 2026-12-08).
  Hence `-MFile::Glob=:bsd_glob`.

This skeleton is the upper limit of the perl form: when it needs more options than `--status` or more branches, switch to Python
([python-skeleton.md](python-skeleton.md); global rule `modules/ai/_files/rules/script-style.md` in the nix-darwin repository).
