# ft42-jail

The native execution supervisor for ft42, written in Rust. First step of an
incremental port of the program to Rust, starting with the part that matters
most: the code that runs untrusted student code.

**Phase 1 — supervise mode.** Run one command with resource limits
(`RLIMIT_AS`, `RLIMIT_FSIZE`), a timeout, and an output cap, and leave nothing
of it running: what it started is killed when it ends, `setsid` or not, and so
is everything if ft42 itself ends. A drop-in for the core of
`ft42.core.runner.run`.

**Phase 2 — jail mode.** Build the kernel-isolation command around the child
and `exec` it. The isolation invariants live here, in the compiled core, not in
Python: read-only system paths, `/proc`, `/dev`, a `/tmp` tmpfs, `--unshare-all`
(no network, pids or IPC), `--die-with-parent`, `--new-session`. The boundary
itself is still `bwrap`, kept deliberately: on modern Ubuntu an arbitrary binary
cannot open an unprivileged user namespace (AppArmor allows it only to binaries
that ship a profile, which `bwrap` has), so re-implementing it would be a
portability regression, not a gain.

In normal use a supervise-mode process wraps a jail-mode one, so the limits and
the sandbox are one pipeline:
`ft42-jail(limits) -> ft42-jail(--jail) -> bwrap -> CMD`.

**Phase 3 — seccomp (on by default).** With `--seccomp`, jail mode
passes a classic-BPF filter to bwrap's `--seccomp`, applied to the sandboxed
process only. It is a blocklist (default ALLOW) of a handful of syscalls no 42
exercise uses — mount/umount2, pivot_root, swap, reboot, kernel modules, kexec,
bpf, perf_event_open, keyrings, and setting the clock — returning `EPERM`
rather than killing, to keep false positives out. **Not ptrace**: Address­
Sanitizer's LeakSanitizer uses `PTRACE_ATTACH` for its leak scan, so blocking it
would hide a leak (a false PASS); the pid namespace already confines ptrace to
the exercise's own processes. ft42 turns it on by default and `FT42_SECCOMP=0`
opts out.

It is **optional**. When the binary is absent, ft42 uses its Python path, which
behaves identically (it builds the `bwrap` line itself, or falls back to its
pattern screen when there is no `bwrap`). Linux only.

## Build

```sh
cargo build --release
# binary at target/release/ft42-jail
```

## Use from ft42

ft42 finds the binary via, in order: the `FT42_JAIL` environment variable (a
path), a copy bundled at `ft42/bin/ft42-jail`, or the `PATH`. `FT42_NO_JAIL=1`
forces the Python path.

```sh
FT42_JAIL=$(pwd)/target/release/ft42-jail python -m pytest tests/test_jail_helper.py
```

## Contract

Supervise mode (no `--jail`):

```
ft42-jail --cwd DIR --timeout-ms N --max-output BYTES
          [--max-memory BYTES] [--max-file-size BYTES]
          [--parent PID] [--fence]
          --stdout-file FILE --stderr-file FILE -- CMD ARGS...
```

- The child inherits this process's environment (the caller sets it) and this
  process's stdin.
- The child's stdout/stderr are captured, each capped at `--max-output`, and
  written to the two files.
- `--parent PID` is the caller: when it ends, whatever ended it, so does the
  command. `--fence` keeps the command from signalling this process (Landlock,
  from Linux 6.12 on; before that it does nothing).
- A single JSON object is printed to stdout:
  `{"exit":<int|null>,"signal":<int|null>,"timed_out":<bool>,"overflow":<bool>,"spawn_error":<bool>}`.

Jail mode (first argument is `--jail`): builds the `bwrap` command and `exec`s
it, replacing itself. No output is captured and no JSON is printed — a
supervise-mode parent does that.

```
ft42-jail --jail [--bwrap PATH] [--seccomp] [--clearenv]
          [--ro DIR]... [--ro-bind SRC DST]... [--rw DIR]...
          [--chdir DIR] [--setenv K=V]... -- CMD ARGS...
```

- `--ro DIR` binds `DIR` read-only at the same path; `--ro-bind SRC DST` binds
  `SRC` read-only at `DST`; `--rw DIR` is the only writable bind.
- `--clearenv` empties the sandbox environment before the `--setenv` variables
  are set, so nothing from the caller (tokens, an SSH agent socket, LD_PRELOAD)
  leaks in; ft42 always passes it.
- The read-only system paths, `/proc`, `/dev`, the `/tmp` tmpfs and the
  `--unshare-all`/`--die-with-parent`/`--new-session` flags are added by the
  core, not the caller.
