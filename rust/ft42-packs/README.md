# ft42-packs

The native pack parser for ft42, written in Rust. Part of the incremental port
of the program to Rust.

It reads an exercise TOML file and prints the parsed exercises as a JSON array,
reproducing the mapping and validation of the Python loaders (`ft42.core.*pack`)
— which fields are required, their types and defaults — not just the raw TOML
read. The grading pipeline depends on this being correct, so a parity test
checks it against the Python loaders over every shipped pack file.

It is **optional**. When the binary is absent, or on any sign it could not run
(bad TOML, a rejected file), ft42 uses its `tomllib` path, which behaves
identically and raises the exact author-facing error. The binary never has to
reproduce those error messages: it just exits non-zero and the Python side
takes over.

## Build

```sh
cargo build --release
# binary at target/release/ft42-packs
```

## Use from ft42

ft42 finds the binary via, in order: the `FT42_PACKS` environment variable (a
path), a copy bundled at `ft42/bin/ft42-packs`, or the `PATH`. `FT42_NO_PACKS=1`
forces the Python path.

```sh
FT42_PACKS=$(pwd)/target/release/ft42-packs python -m pytest tests/test_packs_native.py
```

## Contract

```
ft42-packs shell FILE     # shell exercises -> JSON array on stdout
ft42-packs shell-2 FILE   # a file that says `format = "shell-2"`; also make-2
ft42-packs c FILE         # C (exam) exercises -> JSON array on stdout
ft42-packs make FILE      # Makefile exercises -> JSON array on stdout
ft42-packs concepts FILE  # curriculum concepts -> JSON array on stdout
ft42-packs items FILE     # curriculum items -> JSON array on stdout
ft42-packs library CONCEPT LANG   # one page (text on stdin) -> JSON object
ft42-packs i18n DIR       # a language's translations -> JSON object {id: entry}
ft42-packs curriculum     # {concepts,items} JSON on stdin -> {order} (validated)
```

On success it prints JSON (an array, or a single object for `library`, `i18n`
and `curriculum`) and exits 0. On any problem it exits non-zero; the caller
falls back to Python. `library` reads the page text from stdin rather than a
file, since `library.parse` works on text; `i18n` takes a directory and walks
it. `curriculum` is the one that is not parsing at all: it reads an
already-parsed `{concepts, items}` graph as JSON on stdin, validates it
(references exist, no requirement of a higher level, item references exist, no
cycles) and returns the stable concept order — so when it rejects a graph, the
Python validator re-runs to raise the exact author-facing error.
