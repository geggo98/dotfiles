# File System: What a Fake Must Model

Read this when code writes files it must find intact later (state, exports, caches, uploads), or when you choose between an in-memory file system and a temporary directory. Sources read on 2026-11-27.

## Model These

- **Torn and partial writes.** A crash mid-write leaves a prefix, or a file of the right size with stale content. The fake must be able to stop a write after k bytes and "crash".
- **Rename atomicity, and its limit.** Linux `rename(2)`: if the target exists, "it will be atomically replaced, so that there is no point at which another process attempting to access newpath will find it missing", but "there will probably be a window in which both oldpath and newpath refer to the file being renamed" (https://man7.org/linux/man-pages/man2/rename.2.html). Atomic for other processes is not durable across a crash. `fsync(2)`: "Calling fsync() does not necessarily ensure that the entry in the directory containing the file has also reached disk. For that an explicit fsync() on a file descriptor for the directory is also needed" (https://man7.org/linux/man-pages/man2/fsync.2.html).
- **Fsync order.** Pillai et al. analysed eleven widely used systems, found "a total of 60 vulnerabilities", and showed that the persistence properties those systems relied on "vary widely among six popular Linux file systems" ("All File Systems Are Not Created Equal", OSDI 2014, https://www.usenix.org/conference/osdi14/technical-sessions/presentation/pillai).
- **Errors.** Disk full, permission denied, read-only file system, file vanished between listing and opening.

The core should not see these details at all. Put "store this blob durably" behind a port; the adapter does write-to-temp, fsync, rename, fsync directory. Then only the adapter needs crash tests, and the core uses a simple fake.

## Crash Testing the Adapter

SQLite's crash tests show the method: a child process "randomly crashes somewhere in the middle of a write operation. A special VFS randomly reorders and corrupts the unsynchronized write operations"; afterwards the test checks that the changes "either completed successfully or else were completely rolled back" (https://www.sqlite.org/testing.html §3.3, page dated 2026-04-21). For an adapter:

1. Wrap the file operations so that call N "crashes": the wrapper stops, keeps what was fsynced, and drops or truncates what was not.
2. Re-open with the adapter and check the requirement: the old version or the new version, never a mix, never a missing file.
3. Raise N until the operation completes (`../simulation.md`).

## In-Memory File Systems: Fidelity Limits

| Tool | Stated limit |
|---|---|
| Jimfs (Java NIO) | "modeled after UNIX and may not exactly match any particular real file system or platform" (https://github.com/google/jimfs) |
| pyfakefs (Python) | "will not work with Python libraries that use C libraries to access the file system" (https://github.com/pytest-dev/pyfakefs) |
| memfs (Node), afero `MemMapFs` (Go) | no fidelity statement found; treat crash and fsync behaviour as absent |

None of them models crashes or fsync. Use them for path logic and error paths, a temporary directory on the real file system for the adapter's tests, and a crash wrapper for durability.
