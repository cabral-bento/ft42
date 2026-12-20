# ft42-jail

The native execution supervisor for ft42, written in Rust. First step of an
incremental port of the program to Rust, starting with the part that matters
most: the code that runs untrusted student code.

**Phase 1 (this crate today):** run one command with resource limits
(`RLIMIT_AS`, `RLIMIT_FSIZE`), a timeout, and an output cap, in its own session
so the timeout kills the whole process group. It is a drop-in for the core of
`ft42.core.runner.run`; isolation (namespaces, read-only mounts, seccomp) comes
in later phases.

It is **optional**. When the binary is absent, ft42 uses its Python path, which
behaves identically. Linux only.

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

```
ft42-jail --cwd DIR --timeout-ms N --out-cap BYTES
          [--mem BYTES] [--fsize BYTES]
          --stdout FILE --stderr FILE -- CMD ARGS...
```

- The child inherits this process's environment (the caller sets it) and this
  process's stdin.
- The child's stdout/stderr are captured, each capped at `--out-cap`, and
  written to the two files.
- A single JSON object is printed to stdout:
  `{"exit":<int|null>,"signal":<int|null>,"timed_out":<bool>,"overflow":<bool>,"spawn_error":<bool>}`.
