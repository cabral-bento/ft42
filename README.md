# ft42

[![tests](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml/badge.svg)](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml)
[![license: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![python: 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)

> A terminal tool for the [42](https://42.fr) curriculum: test projects, practice
> exams and train shell, Makefile and Python — from the Piscine to the end of
> Common Core.

<p align="center">
  <img src="docs/assets/ft42.svg" alt="ft42 home menu running in the terminal" width="760">
</p>

ft42 runs from a single command, with no dependencies beyond the Python standard
library, and with one idea at its core: **never blame correct code**. Every
verdict says whose fault it is — your code, the test, the exercise or the
environment — and never pins it on you when the problem is not yours.

**838 exercises · 228 library pages in 3 languages · 24 project contracts · 746 tests (1,864 cases)**

## Highlights

- **Four practice tracks** — shell, Makefile, C exams and Python — each graded by
  an oracle, with a hint, a reference solution and an explanation.
- **Testers for 24 Common Core projects**, from libft to Inception, run against
  an isolated copy of your work.
- **Memory checking** with AddressSanitizer and valgrind, with blame assigned to
  the right stack frame.
- **A library** of 228 pages (one per concept) in Portuguese, English and French.
- **Isolation via `bubblewrap`**: whatever runs cannot write outside the working
  folder, cannot see your `HOME`, and has no network.
- **A full terminal application**: menu, key and arrow navigation, saved
  progress, three interface languages.

## Installation

You need **Python 3.11+** and, for real isolation, `bubblewrap`.

```bash
git clone https://github.com/cabral-bento/ft42.git
cd ft42
./instalar.sh     # creates an `ft42` alias; copies nothing
ft42 doctor       # shows what you have and what is missing
```

For development, an editable install with `pip`:

```bash
pip install -e .
```

## Getting started

```bash
ft42                  # the menu: pick what to do; enter resumes where you left off
ft42 shell 22         # open shell exercise 22
ft42 rendu --exam     # exam simulator, like the real one
ft42 project          # evaluate the project in the current folder
ft42 list             # every exercise, with ✔ for the ones you have done
```

On any screen: `enter` continues, `v` goes back, `/` searches, `?` helps, `q`
quits; arrows and numbers navigate.

## What a verdict looks like

`ft42 project`, run inside a project folder, evaluates an **isolated copy** of
your work and reports the diff between the contract and reality:

```text
 Libft  —  lib
 contract 19.3 · evaluated on an isolated copy

  ✘ Functions not allowed: strlen
    The subject allows only: free, malloc, write
    → Check with `nm -u libft.a`.

  ✘ Norm: ft_strlen.c
    ft_strlen.c:1 · 1 norm error(s)
    → Run `norminette` on that file and fix it from top to bottom.

  ✘ Prototype missing: ft_atoi
    The subject requires `int ft_atoi(const char *nptr);`.
    → Add it to libft.h.
```

Every line is a diff between the declared contract (`subject.toml`) and your
code, with the exact file, line and fix. A memory leak names the precise stack
frame that owns it — and a leak that belongs to the test harness, not to you, is
**never** counted against you. The exercises grade the same way, by an oracle:
answer and reference run side by side and their stdout, status and file tree are
compared.

## Commands

| Command | What it does |
|---|---|
| `ft42` | the main menu |
| `ft42 shell 22` · `ft42 shell make/030` | open an exercise from a track |
| `ft42 list` | every exercise, with ✔ done and ↑ above your level |
| `ft42 rendu` | practise exams in a folder (statement + answer in your editor) |
| `ft42 rendu --exam` · `--watch` · `--review` · `--weak` | simulator · grade on save · review · train weaknesses |
| `ft42 exame --minutos 180` | timed exam session |
| `ft42 project [-v] [--json]` | evaluate a project (verbose · JSON report) |
| `ft42 project --audit` | generate the audit script (Born2beroot) |
| `ft42 read ponteiros` | open a library page (concept names are the page slugs) |
| `ft42 next` · `ft42 progress` | what to do next · your ladder of concepts |
| `ft42 declarar makefile` · `--nivel 2` | declare what you already know |
| `ft42 progress --export p.json` | carry progress to another machine |
| `ft42 lingua en` · `ft42 doctor` · `ft42 --versao` | language · diagnostics · version |

Commands have Portuguese and English names (`read`/`ler`, `exam`/`exame`,
`--level`/`--nivel`): both work.

## Content

| Track | Exercises | Level | How it is graded |
|---|---|---|---|
| **shell** | 213 | 0–4 | oracle: answer and reference run in the same folder; stdout, stderr, status and the file tree are compared |
| **Makefile** | 212 | 1–4 | transcript: which files were born, changed or vanished at each step (relink, `clean`/`fclean`/`re`) |
| **exams** | 201 | 2–5 | C oracle: your `.c` built with the reference's `main`, forbidden functions via `nm`, and a **sanitizer** pass |
| **Python** | 212 | 4–5 | oracle in separate processes; syntax via `ast.parse`, forbidden imports by structure |

Each exercise carries a statement, a reference solution, hints that grow more
concrete on each failure, and an explanation. The solution appears after three
failed attempts.

The **24 project contracts** cover the five shapes of the C projects (libft,
ft_printf, push_swap, get_next_line, Born2beroot), Codexion (threads, with the
log as oracle), Inception (read without Docker) and 17 Python projects. Each one
is detailed in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## How it works

- **Attribution.** `core/attribution.py` reads the ASan or valgrind stack trace
  and finds the first attributable frame. If only test frames are present, it
  does not count against you. A leak follows *ownership*, not access.
- **The subject as data.** Each project declares its files, allowed functions and
  prototypes in a `subject.toml`; the report is the diff between the contract and
  reality.
- **The ladder.** 107 concepts across six levels answer "what do I do now?" — but
  nothing is locked: any exercise opens at any time.
- **Rules born from measured bugs** — the binary is deleted before compiling,
  comparison runs in separate processes, and nothing is compared against
  undefined behaviour.

The decisions behind all of this, and the false PASS/FAIL results that motivated
the project, are in **[docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md)**.

## Security

Answers and projects run isolated by `bubblewrap`: read-only system, only the
working folder writable, no network. Without `bwrap`, there is a degraded mode
that refuses destructive patterns — and that **says it is not a security
boundary**.

Report an isolation escape privately — see [SECURITY.md](SECURITY.md). The log of
attacks carried out against ft42 itself is in
[docs/SECURITY-FINDINGS.md](docs/SECURITY-FINDINGS.md).

## Documentation

- [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) — design, attribution and the
  testers from the inside.
- [docs/CONTENT.md](docs/CONTENT.md) — the content plan, batch by batch.
- [docs/ROADMAP.md](docs/ROADMAP.md) — overall plan and risk log.
- [docs/SECURITY-FINDINGS.md](docs/SECURITY-FINDINGS.md) — attacks and fixes.

## Development

```bash
python3 -m pytest        # the whole suite (takes a few minutes)
python3 -m pytest tests/test_jail.py -q
```

There are 746 test functions (1,864 cases with parametrization); half compile and
run real code. The ones that need a missing tool (`bwrap`, `valgrind`,
`norminette`) or local projects skip themselves. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## Contributing

Ideas, exercises and fixes are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains
how to get it running, test it and open a PR.

## License

[Apache License 2.0](LICENSE). The test content — exercises, cases and pages — is
original, written from scratch; ft42 drew inspiration from francinette and
42_examshell without copying their code (see [NOTICE](NOTICE)).
