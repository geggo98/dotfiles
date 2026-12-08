# Skeleton: Python

The same behaviour as [perl-skeleton.md](perl-skeleton.md).
For a real script, the shebang and PEP-723 header of the global rule
`modules/ai/_files/rules/script-style.md` (nix-darwin repository) apply.
The real work is the child process in the `subprocess.run` line (here `sleep 0.2`, then it writes `ok` into the temporary file).
The output strings are German, as in the measured run.

Run on 2026-12-08 with Python 3.14.10 and macOS 26.6.2, the code block below copied unchanged into a scratch directory,
40 items unless the case says otherwise.
Each interrupt came 1.1 s after the start, while a child was working:

| Case | Exit | Summary or effect |
|---|---|---|
| three arguments | 2 | `usage: run.py [--status] <liste> <outdir>` |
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
For the child-only case, the work step was changed as in [perl-skeleton.md](perl-skeleton.md).

```python
#!/usr/bin/env python3
"""usage: run.py [--status] <liste> <outdir>   (Element = Zeile ohne Leerraum am Rand; <outdir> muss existieren; Ergebnis = <outdir>/<element>)"""
import fcntl, glob, os, signal, subprocess, sys, time

status_only = sys.argv[1:2] == ["--status"]
args = sys.argv[2:] if status_only else sys.argv[1:]
if len(args) != 2 or not os.access(args[0], os.R_OK) or not os.path.isdir(args[1]):
    print("usage: run.py [--status] <liste> <outdir>", file=sys.stderr); sys.exit(2)
lst, out = args
statusf = f"{out}/.run.status"

def info():                                   # nur Anzeige, nie Grundlage fürs Wiederaufsetzen
    pid = (open(statusf).read().split() or ["?"])[0].removeprefix("pid=") if os.path.exists(statusf) else "?"
    et = subprocess.run(["ps", "-o", "etime=", "-p", pid], capture_output=True, text=True).stdout.strip()
    return f"pid={pid} läuft seit {et or '? (Prozess weg)'}"

lock = open(f"{out}/.run.lock", "a")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # Lock-Probe; der Kernel gibt den Lock beim Tod frei
except BlockingIOError:
    print("läuft bereits:", info(), file=sys.stderr); sys.exit(75)   # 75 = EX_TEMPFAIL
if status_only:
    print("läuft nicht"); sys.exit(0)           # Lock war frei, also lief keiner
open(statusf, "w").write(f"pid={os.getpid()} start={time.ctime()}\n")

clean = 0
for f in glob.glob(f"{glob.escape(out)}/*.tmp.*"):       # CLEANUP: Reste früherer Abbrüche
    os.unlink(f); clean += 1

stop = []
for s in (signal.SIGINT, signal.SIGTERM):
    signal.signal(s, lambda sig, _f: stop.append(sig))   # nur Flag; geprüft vor jedem Element und nach der Arbeit

items = [line.strip() for line in open(lst) if line.strip()]   # ein Element je Zeile, Leerzeilen zählen nicht
t0 = last = time.monotonic()
ok = skip = err = n = 0
for item in items:
    if stop: break
    n += 1; dest = f"{out}/{item}"
    if os.path.exists(dest) and os.path.getsize(dest) > 0:          # SKIP; Größe > 0 ist Platzhalter für die echte Prüfung
        skip += 1
    else:
        tmp = f"{dest}.tmp.{os.getpid()}"
        rc = subprocess.run(["sh", "-c", 'sleep 0.2 && echo ok > "$1"', "work", tmp, item]).returncode  # <- die eigentliche Arbeit: $1 = Temp-Datei, $2 = Element
        if not stop and (sig := {-2: 2, 130: 2, -15: 15, 143: 15}.get(rc)):
            stop.append(sig)                                        # Kind starb an INT/TERM oder endete mit 130/143
        if stop or rc != 0 or not (os.path.exists(tmp) and os.path.getsize(tmp) > 0):
            if os.path.exists(tmp): os.unlink(tmp)                  # verwerfen, nie halb veröffentlichen
            if stop:
                n -= 1; break                                       # Abbruch: Element gilt als nicht erledigt
            err += 1
        else:
            os.replace(tmp, dest); ok += 1                          # Größe > 0 (Platzhalter für die echte Prüfung): atomar
    now = time.monotonic()
    if now - last >= 1 or n == len(items):                          # gedrosselt, Zeilen statt \r
        last = now; el = now - t0; rate = ok / el                   # nur echte Arbeit zählt
        eta = f"{(len(items) - n) / rate:.0f}s" if rate else "?"
        print(f"{n}/{len(items)}  {rate:.1f}/s  ETA {eta}  elapsed {el:.0f}s", file=sys.stderr)

print(f"{ok} ok, {skip} skip, {err} error, {clean} cleanup, {len(items) - n} übrig — "
      + ("abgebrochen" if stop else "der nächste Lauf wiederholt die Fehler" if err else "nichts mehr zu tun"),
      file=sys.stderr)
sys.exit(128 + stop[0] if stop else 1 if err else 0)
```
