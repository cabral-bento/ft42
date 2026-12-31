# ft42

[![tests](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml/badge.svg)](https://github.com/cabral-bento/ft42/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/cabral-bento/ft42)](https://github.com/cabral-bento/ft42/releases/latest)
[![license: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![python: 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

> A terminal tool for the [42](https://42.fr) curriculum: test projects, practise
> exams, and train shell, Makefile and Python — with verdicts that never blame
> correct code.

<p align="center">
  <img src="docs/assets/ft42.svg" alt="ft42 home menu running in the terminal" width="760">
</p>

ft42 is one command with no dependencies beyond the Python standard library. It
covers the curriculum from the Piscine to the end of Common Core, and it is built
on one idea: **never blame correct code**. Every verdict says whose fault it is
(your code, the test, the exercise or the environment) and never pins it on you
when the problem is not yours.

**864 exercises · 107 concepts · 76 library pages in 3 languages · 24 project contracts · over 6,900 test cases**

**Contributors wanted.** There are [tasks for a first contribution](https://github.com/cabral-bento/ft42/labels/good%20first%20issue),
and [one of them](https://github.com/cabral-bento/ft42/issues/15) needs no
programming: try ft42 on your computer and tell us what happened.
[CONTRIBUTING.md](CONTRIBUTING.md) says how to begin.

## Contents

- [Highlights](#highlights)
- [Installation](#installation)
- [Quick start](#quick-start)
- [The timed exam](#the-timed-exam)
- [Where your answers are](#where-your-answers-are)
- [What a verdict looks like](#what-a-verdict-looks-like)
- [Commands](#commands)
- [Content](#content)
- [How it works](#how-it-works)
- [Security](#security)
- [Native core (Rust, optional)](#native-core-rust-optional)
- [Documentation](#documentation)
- [Development and contributing](#development-and-contributing)
- [License](#license)

## Highlights

- **Four practice tracks**: shell, Makefile, exams and Python. Each one is
  graded by an oracle and comes with a reference solution; all but the 70 exam
  exercises of ranks 02 to 06 also have hints and an explanation.
- **Testers for 24 Common Core projects**, from libft to Inception, run against
  an isolated copy of your work.
- **Memory checking** with AddressSanitizer and valgrind, with the blame put on
  the right stack frame.
- **A library** of 76 pages, each in Portuguese, English and French.
- **Isolation with `bubblewrap`**: whatever runs cannot write outside the working
  folder, cannot see your `HOME`, and has no network. ft42 checks that the
  isolation really works, and says so when it does not.
- **A full terminal application**: menu, key and arrow navigation, saved
  progress, three interface languages.
- **An optional native core in Rust** for running answers and reading content,
  with the Python path always there as a fallback.

## Installation

### Requirements

| Tool | Status | Needed for |
|---|---|---|
| Python 3.10+, `bash`, `cc`, `make` | required | running ft42 and the exercises |
| `bubblewrap` (`bwrap`) | strongly recommended | real isolation of answers and projects (see [Security](#security)) |
| `norminette` | recommended | the Norm check |
| `valgrind` | recommended | a second opinion on leaks |
| `git` | recommended | `git clone`, and copying a project while respecting its `.gitignore` |
| `ft42-jail`, `ft42-packs` | optional | the [native core](#native-core-rust-optional): `ft42-jail` on Linux, `ft42-packs` on Linux, macOS and Windows |

On Debian or Ubuntu:
`sudo apt install bash gcc make python3 pipx valgrind bubblewrap git libasan8`,
and then `pipx install norminette`. `./instalar.sh` and `ft42 doctor` print only
what you are missing. Without `sudo`, ask whoever runs the machine: ft42 opens
all the same.

ft42 is only tested on Linux. Elsewhere there is no `bubblewrap`, so nothing is
isolated.

### Get it and open it

```bash
git clone https://github.com/cabral-bento/ft42.git
cd ft42
./bin/ft42        # opens the menu; installs nothing and needs no sudo
```

### Have `ft42` in every folder

```bash
./instalar.sh     # links ~/.local/bin/ft42 to this folder; copies nothing
```

If `~/.local/bin` is not on your `PATH`, the installer prints the line to add
for your shell. To use another folder, set `FT42_BINDIR`. Because it is a link
and not a copy, a `git pull` updates the tool.

The examples below use `ft42`; without the link, use `./bin/ft42`.

### Check your setup

```bash
ft42 doctor       # tools, isolation and content: what you have and what is missing
```

### From a release

Every [release](https://github.com/cabral-bento/ft42/releases) ships a wheel
(`.whl`) and a source archive (`.tar.gz`); the content is inside the wheel,
which stays pure Python. Since v1.20.0, every release also attaches the native
core as separate files (see [Native core](#native-core-rust-optional)).

The wheel goes in an environment of its own, with no network:
`python3 -m venv ~/ft42-venv`, then `~/ft42-venv/bin/pip install` with the path
of the `.whl`. It opens with `~/ft42-venv/bin/ft42`. On Debian and Ubuntu, the
first command needs the package `python3-venv`, which the `apt` line above
brings along with `pipx`. If you do not have it and have no `sudo`, use the
clone: it needs no environment.

Since v2.2.0, a release also has `SHA256SUMS`: next to the files you downloaded,
`sha256sum -c --ignore-missing SHA256SUMS` says whether they arrived whole.

### Go back to an earlier version

In the clone, `git checkout v2.1.0`; `git switch main` returns to the newest
one. With the wheel, install the older `.whl` in the same way. Your progress is
in `~/.ft42` and not in the version, so nothing is lost in either direction. An
exercise that only the newer version has does not count as solved while you are
in the older one; it counts again when you return.

This page describes the `main` branch, which may be ahead of the last release.

## Quick start

```bash
ft42                  # the menu; enter resumes where you left off
ft42 shell 22         # open shell exercise 22
ft42 exam             # timed exam, like the real one
ft42 project          # evaluate the project in the current folder
ft42 list             # every exercise, and which ones you have done
```

The keys are English initials, the same in the three languages. On any screen:

| Key | What it does |
|---|---|
| `enter` | the main action of the screen: continue, open, grade |
| `b` | back one level (also `←` and `Esc`) |
| `m` | the menu |
| `n` / `p` | next and previous page, when something does not fit |
| `/` | search: `/pipe` goes straight there |
| `?` | the keys of the screen you are on |
| `q` | quit |

Arrows and numbers choose from a list. An exercise adds `e` (open it in your
editor), `h` (hint, and after three failures the solution, if you say `y`), `s`
(skip) and `l` (library). A list adds `f` (filter), and a project `t` (how to
test it). Whatever ends something asks first, and only `y` is a yes.

Every screen has the same top: where you are, with the count of that place, and
under it a band with what there is to do now, or how the last answer went.

## The timed exam

From the menu: **Exams**, then **Rank 02** (in C, four levels) or **Rank 03**
(in Python, six levels), and **Take the exam**. Each level has one exercise drawn
at random. You have 180 minutes, and no hints or solutions; you only move on when
you pass. The rank 03 exercises were written for ft42 and ask for a function that
returns a value, with no imports.

The screen always shows the file to write in, the level, the time left and the
hour it ends. You write in your own editor (`e` opens it), save, and `enter`
grades. Each exam keeps its answers in a folder of its own, `exam-1/` and so on,
inside [the folder of your answers](#where-your-answers-are), and what you wrote
while practising is never used.

The clock does not stop when you quit: run `ft42` again and `enter` goes back to
the exam. To end it early, type `finish`, and then `y`. The library stays closed
until the exam is over. The format is approximate, because 42 does not publish
the official one.

## Where your answers are

- If you cloned ft42 inside your home folder: in `work/`, inside the clone.
- Otherwise (a clone somewhere else, or an install from a release): in
  `~/ft42-rendu`.
- If you already had answers in `~/ft42-rendu`, they stay there. The menu asks
  you once whether you want to move to `work/`.

To see the folder or change it, open `ft42` and choose `10` (Settings), then `5`
(Folder). Changing copies your answers and checks the copies; the old folder is
never deleted. During an exam the folder does not change.

**Deleting the clone deletes the answers in `work/`, and so does
`git clean -ffdx`.** (`git pull` and `git clean -fdx` leave them alone.) Before
you do either, choose "in your home" on that same screen, or copy the folder
yourself, from inside the clone:

```bash
cp -r work ~/ft42-answers
```

Your progress is apart, in `~/.ft42`. When an update changes how it is stored,
ft42 first leaves a copy beside it, `progress.db.v0-<date>-<time>`, and keeps
the last three. To go back to one, close ft42 and copy it over `progress.db`.
[USAGE.md](USAGE.md) says what else is
good to know about your data, about running other people's code, and about what
to expect from ft42.

## What a verdict looks like

**In an exercise**, a wrong answer shows where your output differs from the one
expected:

<p align="center">
  <img src="docs/assets/exercise-wrong.svg" alt="A wrong answer to shell exercise 22: the first difference, the output expected and the output it got" width="640">
</p>

A right one moves on to the next statement, and explains the idea behind the one
you passed below it:

<p align="center">
  <img src="docs/assets/exercise-right.svg" alt="A right answer to shell exercise 22: the next exercise, and below it why uniq needs sort" width="640">
</p>

**In a project**, `ft42 project`, run inside its folder, evaluates an **isolated copy** of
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

 would fail   3 blocking · 1 failing · 42/43 cases passed
 not checked:
 · `make all` · `make re` — the rule exists, but I only ran `make bonus`
```

Each line compares the declared contract (`subject.toml`) with your code, and
gives the exact file, line and fix. A memory leak names the stack frame that owns
it, and a leak that belongs to the test harness is **never** counted against
you.

The last lines are one of three answers, and always the list of what was not
checked: a phase that did not run is never marked as passed.

| Answer | Exit code | Meaning |
|---|---|---|
| no failures in what I checked | 0 | what your code does was compared, and nothing is wrong |
| would fail | 1 | at least one failure is yours |
| I could not evaluate it | 3 | nothing wrong was found, but what your code does was not checked |

Exit code 2 is a wrong command, or a folder whose project ft42 does not
recognise: it says which ones it may be, and `--subject` picks one.

## Commands

The command and flag names are English. The help text and the library are
still multilingual (Portuguese, English and French), chosen with `--lang` or
the `language` command.

**Practice**

| Command | What it does |
|---|---|
| `ft42` | the main menu |
| `ft42 shell 22` · `ft42 shell make/030` | open an exercise (number, id or title) |
| `ft42 list` | every exercise: the ones done are marked |
| `ft42 reset <exercise>` | erase the history of an exercise |

**Exams**

| Command | What it does |
|---|---|
| `ft42 drill` | practise exams in a folder, statement and answer in your editor |
| `ft42 drill --watch` · `--review` · `--weak` · `--random` | grade on save · do again, from an empty file, what you solved days ago · train weak spots · shuffle |
| `ft42 exam --minutes 180 --rank 02` | the [timed exam](#the-timed-exam), on the screen the menu opens; also `--rank 03`; the other ranks open what there is to train |
| `ft42 drill --grade` · `--status` | grade the exercise you are at, in an exam too · where you are |

**Projects**

| Command | What it does |
|---|---|
| `ft42 project [-v] [--json]` | evaluate a project (verbose · JSON report) |
| `ft42 project --audit` | print the audit script (Born2beroot) |
| `ft42 path [project]` | the Common Core by milestone, or one project |

**Library and progress**

| Command | What it does |
|---|---|
| `ft42 read ponteiro` | open a library page (concept id or part of its name) |
| `ft42 next` · `ft42 progress` | what to do next · how much of each track you did |
| `ft42 declare makefile` · `--level 2` | declare what you already know |
| `ft42 progress --export p.json` · `--import p.json` | carry progress to another machine |

**Settings**

| Command | What it does |
|---|---|
| `ft42 language en` | interface and library language (`pt`, `en`, `fr`) |
| `ft42 doctor` | tools, safety and content |
| `ft42 --version` | the version and what changed |

The look is in the menu, `10` (Settings): what is drawn, 9 colour themes and 5
logos. The arrows show each one on the whole screen; enter saves it. The font is
your terminal's.

<p align="center">
  <img src="docs/assets/themes.svg" alt="The menu in four of the nine colour themes: night, paper, dracula and phosphor" width="900">
</p>

## Content

| Track | Exercises | Level | How it is graded |
|---|---|---|---|
| **shell** | 213 | 0–4 | oracle: answer and reference run in the same folder; stdout, stderr, status and the file tree are compared; where a script is asked for, what it does when it runs |
| **Makefile** | 212 | 1–4 | transcript: which files were born, changed or vanished at each step (relink, `clean`/`fclean`/`re`) |
| **exams** | 223 | 2–5 | 205 in C, with an oracle: your `.c` built with the reference's `main`, forbidden functions via `nm`, and a **sanitizer** pass; 18 in Python, for rank 03: your function is called, and what it returns is compared |
| **Python** | 216 | 1–5 | oracle in separate processes; syntax via `ast.parse`, forbidden imports by structure; where a function is asked for, it is called and what it returns is compared |

Each exercise has a statement and a reference solution, which you can ask to see
after three failed attempts. All but the 70 exam exercises of ranks 02 to 06 also have hints
that get more concrete after each failure, and an explanation.

The **24 project contracts** cover the five shapes of the C projects (libft,
ft_printf, push_swap, get_next_line, Born2beroot), Codexion (threads, with the
log as oracle), Inception (read without Docker) and 17 Python projects. Each one
is detailed in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## How it works

- **Attribution.** `src/ft42/core/attribution.py` reads the ASan or valgrind
  stack trace and finds the first attributable frame. If only test frames are
  present, it does not count against you. A leak follows *ownership*, not access.
- **The subject as data.** Each project declares its files, allowed functions and
  prototypes in a `subject.toml`; the report is the diff between the contract and
  reality.
- **The ladder.** 107 concepts across six levels (0 to 5) answer "what do I do
  now?", but nothing is locked: any exercise opens at any time.
- **Rules born from measured bugs.** The binary is deleted before compiling,
  comparison runs in separate processes, and nothing is compared against
  undefined behaviour.

The decisions behind all of this, and the false PASS/FAIL results that started
the project, are in **[docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md)**.

## Security

Answers and projects run isolated by `bubblewrap`: read-only system, only the
working folder writable, no network. ft42 does not trust the mere presence of
`bwrap`: it runs a small test once to check that `bwrap` can really open the
sandbox, and `ft42 doctor` reports one of three states.

| State | What it means |
|---|---|
| isolated | `bwrap` is installed and works: the real boundary is on |
| **not isolated**, `bwrap` cannot isolate | `bwrap` is installed but this system blocks it (on Ubuntu, usually AppArmor restricting unprivileged user namespaces); `doctor` names the setting and profile to check |
| **not isolated**, no `bwrap` | `bubblewrap` is not installed |

In both "not isolated" states a safety net refuses destructive patterns, and
ft42 **says it is not a security boundary**. It never claims a protection it
does not have, and a sandbox that fails to start is never mistaken for your
answer failing.

The sandbox starts from an **empty environment**: only the variables an exercise
needs (`PATH`, `HOME`, `TMPDIR`, `LANG`, `TERM`, ...) are set, so nothing from
your session (tokens, `SSH_AUTH_SOCK`, `LD_PRELOAD`) gets in.

With the native [`ft42-jail`](#native-core-rust-optional), a **seccomp filter is
on by default**: it denies about twenty privileged syscalls no exercise uses
(`mount`, kernel modules, `kexec`, `bpf`, ...) with an error instead of a crash.
`ptrace` is left allowed on purpose, so AddressSanitizer's leak check keeps
working. `FT42_SECCOMP=0` turns the filter off.

Report an isolation escape privately: see [SECURITY.md](SECURITY.md). The log of
attacks carried out against ft42 itself is in
[docs/SECURITY-FINDINGS.md](docs/SECURITY-FINDINGS.md).

## Native core (Rust, optional)

ft42 is being ported to Rust step by step, starting with the code that runs
untrusted student code. Two binaries take over parts of the work. They are
**optional**: when a binary is absent, or fails in any way, ft42 uses its
Python path, which behaves the same. Parity tests check this over every
shipped file. `ft42-jail` is Linux only (`bwrap` and seccomp are Linux
features); `ft42-packs` is portable and ships for Linux, macOS and Windows.

| Binary | What it does |
|---|---|
| `ft42-jail` | runs each command with memory and file size limits (`RLIMIT_AS`, `RLIMIT_FSIZE`), a timeout, an output cap, and nothing left running afterwards; in jail mode it builds the `bubblewrap` sandbox itself (read-only system, a private `/tmp`, no network) |
| `ft42-packs` | reads all the content: the shell, C exam and Makefile packs, the curriculum and the translations; it also validates the curriculum (missing references, cycles) and orders its concepts |

The isolation boundary is still `bubblewrap`; `ft42-jail` drives it.

**Where ft42 looks for each binary**, in this order:

1. an environment variable with its path: `FT42_JAIL` or `FT42_PACKS`;
2. a copy next to the package: `ft42/bin/ft42-jail` or `ft42/bin/ft42-packs`;
3. the binary on the `PATH`.

| Variable | Effect |
|---|---|
| `FT42_NO_JAIL=1` | always use the Python runner |
| `FT42_NO_PACKS=1` | always use the Python loaders |
| `FT42_SECCOMP=0` | turn off the seccomp filter, which is on by default (see [Security](#security)) |

**To install the release binaries** (Linux; on macOS use the `ft42-packs-darwin-*`
file for your Mac, Intel `x86_64` or Apple Silicon `arm64`):

```bash
chmod +x ft42-jail-linux-x86_64 ft42-packs-linux-x86_64
mv ft42-jail-linux-x86_64 ~/.local/bin/ft42-jail
mv ft42-packs-linux-x86_64 ~/.local/bin/ft42-packs
```

On Windows, rename `ft42-packs-windows-x86_64.exe` to `ft42-packs.exe` and put
it on your `PATH`. The macOS and Windows builds ship since v2.0.0.

When `bwrap` works, `ft42 doctor` says whether `ft42-jail` supervises the runs
and whether seccomp is on. How to build them is under
[Development](#development-and-contributing).

## Documentation

| Document | What is inside |
|---|---|
| [USAGE.md](USAGE.md) | using ft42 well: what to expect, your data, other people's code |
| [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) | design, attribution and the testers from the inside |
| [docs/CONTENT.md](docs/CONTENT.md) | the content plan, batch by batch |
| [docs/ROADMAP.md](docs/ROADMAP.md) | overall plan and risk log |
| [docs/SECURITY-FINDINGS.md](docs/SECURITY-FINDINGS.md) | attacks and fixes |
| [rust/ft42-jail/README.md](rust/ft42-jail/README.md) | the native supervisor and sandbox: build, use and contract |
| [rust/ft42-packs/README.md](rust/ft42-packs/README.md) | the native content reader: build, use and contract |

## Development and contributing

```bash
pip install -e ".[dev]"                   # editable install with pytest, ruff, norminette
python3 -m pytest tests/test_jail.py -q   # one file: what you need while you work
python3 -m pytest                         # the whole suite (can take over an hour)
```

There are over 6,900 test cases; many of them
compile and run real code. Tests that need a missing tool (`bwrap`, `valgrind`,
`norminette`) or local projects skip themselves.

**Native core.** With a Rust toolchain, build both binaries and run their
parity tests (without the binaries those tests skip themselves):

```bash
cargo build --release --manifest-path rust/ft42-jail/Cargo.toml
cargo build --release --manifest-path rust/ft42-packs/Cargo.toml
FT42_JAIL=$PWD/rust/ft42-jail/target/release/ft42-jail python3 -m pytest tests/test_jail_helper.py
FT42_PACKS=$PWD/rust/ft42-packs/target/release/ft42-packs python3 -m pytest tests/test_packs_native.py
```

Ideas, exercises and fixes are welcome. [CONTRIBUTING.md](CONTRIBUTING.md)
explains how to get it running, test it and open a PR.

## License

[Apache License 2.0](LICENSE) for ft42's own work. The 70 exam exercises of ranks
02 to 06 come from 42_examshell and remain the work of their authors: they are
included with an authorisation that is for ft42 only (see [NOTICE](NOTICE)).
