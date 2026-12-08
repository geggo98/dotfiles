# Measurements Behind the Rules

The numbers behind points 3 to 5 of [SKILL.md](../SKILL.md). All were measured on 2026-10-01.

## Rate and ETA with SKIPs

Setup: 1000 items, 900 of them already done, the rest 0.2 s of work each. State after one second:

| | Rate | ETA |
|---|---|---|
| `n / elapsed` (SKIPs counted) | 905/s | **0.1 s** |
| real work only | 4.9/s | **19 s** (actually ≈ 19 s) |

The naive form reports "almost done" while nearly everything is still ahead.

## flock

Measured with perl 5.34.1 and python3: lock held, so a second attempt fails;
after `kill -9` of the holder, the lock is free again at once.
`command -v flock` is empty on macOS: the command `flock(1)` does not exist there.

## etime

`ps -o etime= -p <pid>` on macOS printed `00:02`; the format is `[[dd-]hh:]mm:ss`.
