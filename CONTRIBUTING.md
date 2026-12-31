# Contributing to ft42

Thanks for your interest. ft42 is a tool for people going through the 42
curriculum, and it grows with the people who use it. This page explains how to
get the project running, how to test it, and what is expected of a pull request.

## Reporting an error

If ft42 fails an answer you believe is right, or something else goes wrong, open
an [issue on GitHub](https://github.com/cabral-bento/ft42/issues) with:

- the version: the first line of `ft42 --version`;
- the identifier of the exercise, such as `shell/022`, or the name of the
  project;
- your answer, and what ft42 said;
- the output of `ft42 doctor`.

The page is public: take out names, passwords and personal paths first.

If it is a security problem, do not open an issue: see [Security](#security).

## Getting it running

You only need the **Python 3.10+** standard library. There are no runtime
dependencies.

```bash
git clone https://github.com/cabral-bento/ft42.git
cd ft42
./instalar.sh        # links ~/.local/bin/ft42 to this folder
ft42 doctor          # tells you what you have and what is missing (bwrap, cc, make, ...)
```

Alternatively, for development, an editable install with `pip`:

```bash
pip install -e .     # installs the `ft42` command pointing at this folder
```

> Note: use the **editable** install (`-e`). A plain `pip install .` works too,
> but it is a copy: it does not see the changes you make in the repository.

## Running the tests

The suite uses only `pytest`:

```bash
python3 -m pytest tests/test_jail.py -q    # a single file
python3 -m pytest                 # everything: it can take over an hour
```

You do not have to run everything:

1. **While you work**, run the test files of what you touched.
2. **When you open the pull request**, GitHub runs the whole suite, in parts.
   If something there turns red, run only that file on your machine.
3. **What decides whether an answer is right** (a grader, an exercise, the
   sandbox) is tested as you write it, with a right answer that passes and a
   wrong one that fails. An error there tells a student something false.
4. **Every defect found leaves a test**, so that it does not come back.

Many tests adapt to the machine and **skip themselves** when a tool is missing
(`bwrap`, `valgrind`, `norminette`) or a local real project is absent — that is
expected and not a failure. For maximum coverage, have installed:

- `gcc`/`g++`, `make`, `git` — compiling and evaluating;
- `bubblewrap` — real isolation (without it, the jail tests skip);
- `valgrind` — the Codexion memory phase;
- `norminette` (`pip install norminette`) — the norm tests.

## What is expected of a pull request

- **Tests.** New code comes with tests. A fix comes with the test that failed
  before and passes after.
- **No false positives.** The golden rule of a grader: accusing correct code is
  the worst defect it can have. If a test or check could reject a valid answer,
  it does not go in.
- **Standard library only.** No new runtime dependencies. The one bundled
  exception is `tomli`, in `src/ft42/vendor/`, for Python 3.10.
- **Original content.** Exercises and pages written from scratch. **Never** the
  text of official 42 subjects or subject PDFs in the repository — only facts.
- **Three languages.** The interface and the library exist in pt/en/fr; a new
  page or exercise should carry all three (or make room for someone to add them).
- **Commit messages** that explain the *why*, not just the *what*.

## If you use an AI assistant

You may, and you remain the only author: the assistant never appears as a
contributor, in the commits or in the pull request. You answer for every line,
and you have to be able to explain it.

[AGENTS.md](AGENTS.md) has the rules for the assistant, the way we split the work
into roles, and a prompt ready to paste.

## Security

Found a way to escape the isolation? Read [SECURITY.md](SECURITY.md) — report it
privately, not in a public issue.

## License

By contributing, you agree that your contribution is licensed under the
[Apache License 2.0](LICENSE), like the rest of ft42's own work. It does not
cover the 70 exam exercises imported from 42_examshell: they remain the work of
their authors, included with an authorisation that is for ft42 only (see
[NOTICE](NOTICE)).
