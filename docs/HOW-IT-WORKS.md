# How it works — design notes

The decisions behind ft42: why it exists, what sets it apart, and the rules the
engine enforces — each one born from a measured bug. The [README](../README.md)
is the quick view; this page is the why.

## Why we did not start from francinette or examshell

ft42 drew inspiration from two tools:

- **francinette** — a 1174-line Python engine, abandoned by its author, only
  tested on macOS. Its code was not copied. It gave us the good ideas: a copy that
  respects `.gitignore`, automatic project detection, bonus detection from the
  Makefile.
- **42_examshell** — 76 exam exercises from ranks 02 to 06. It gave us the
  practice model and 70 of those exercises, imported with all the statements and
  most of the solutions, test programs and cases. They are included with an
  authorisation that is for ft42 only, and remain the work of their authors (see
  [NOTICE](../NOTICE)).

We measured both against real code and both break trust, in opposite
directions.

**examshell gave PASS to code that does not compile.** The engine kills the
tester by timeout at 10 s, which leaves the `out1`/`out2` binaries behind. On the
next run `gcc` fails and does not write `out2`; the stale binary survives, is
executed, and every diff passes. Reproduced with an `ft_strlen.c` that has `int
i` with no semicolon: `PASSED` (with a party emoji), exit code 0. Root cause: 56 of the 76 testers
never checked the compiler's exit code.

**francinette gave FAIL to correct code.** It reported `Failed tests: strlcat`
for an `ft_strlcat` we compared against libbsd's `strlcat` across 65 combinations
— zero divergences. What it saw was a `15 byte(s) leaked` from AddressSanitizer
in `war-machine/tests/.../ft_strlcat/main.c:34`, which is a `malloc(15)` in the
harness's **own** `main.c`, without a single `free`. The leak belonged to the
test and was blamed on the student.

A false PASS makes you submit with misplaced confidence. A false FAIL makes you
waste hours hunting a bug that does not exist.

## The four requirements, and where they live

| requirement | where it lives |
|---|---|
| **functional correctness** | an oracle on every track, and a per-function harness in the projects |
| **memory safety** | the `memory` phase in projects and a sanitizer pass in the 70 exams, with blame assigned |
| **42 Norm** | the `norm` phase, with `norminette` and the scope limited to what you submit |
| **benchmark** | push_swap: 5 samples per size and the **grade** you would get |

The memory phase was the last to be wired in, and its absence was the tool's
biggest hole: the sanitizer flags existed in `runner.SANITIZE`, the module that
assigns blame existed and was tested — and **nothing called either one**. The
pipeline only told the student to run the sanitizer themselves.

## The core concept: attribution

Every verdict says **whose fault it is**:

```python
Fault.STUDENT      # your code
Fault.HARNESS      # the test code
Fault.EXERCISE     # the statement or the reference solution
Fault.ENVIRONMENT  # runtime, libc, toolchain
Fault.UNKNOWN      # undetermined — and when in doubt, nobody is blamed
```

`core/attribution.py` reads the ASan or valgrind stack trace, filters out the
runtime frames and finds the first attributable frame from the inside out. If a
student frame exists, the fault is theirs, even if `main()` belongs to the
harness. If only harness frames exist, **it does not count against the person**.

The tests for this module use the literal LeakSanitizer output we captured.

### A leak follows ownership, not access

The rule "blame the innermost frame" is right for an **error** — whoever
dereferenced the invalid pointer is the one who did it. For a **leak** it is the
other way around: a function like `ft_strdup` exists **to** allocate, and what it
does is hand ownership to the caller.

    malloc ← ft_strdup(student) ← test(harness)

This stack is the same in two different cases: the test did not free what it
received, or `ft_strdup` lost memory inside. **The stack does not tell them
apart.**

What resolves the ambiguity is a **verified** premise: if the harness always
frees what it receives, the first case does not exist. There is a test that runs
the whole harness against a real libft and fails if a leak appears — and it is
that test that makes the pipeline's `trust_harness=True` legitimate. Without it,
we go back to following ownership and, when in doubt, blaming nobody.

This caught a bug of mine: `teste_ft_lstmap.c` passed `NULL` as `del` to
`ft_lstclear`. The subject does not define that case, and a correct
implementation may do `if (!lst || !del) return;` — which frees nothing. The
harness leaked, and the sanitizer reported the leak in the student's `ft_lstnew`:
francinette's false FAIL, reproduced by me.

### Bug #1, which was invisible

`malloc(strlen(s))` without the `+1` gives the **right output** — the `'\0'`
written in the extra byte almost always belongs to something else in the same
program — and does not crash. It passed the 17 `ft_strdup` cases without a
complaint. On the moulinette, that byte belongs to something else.

The sanitizer pass catches it. **What it does not catch**, and is worth saying:
the exams' `main.c` came from examshell and use generous buffers (the `ft_strcpy`
one allocates 100 bytes for short strings), and an off-by-one that falls inside
that buffer is not an invalid access. Tightening them would make ft42 stricter
than the exam — the direction of the false FAIL — so it is not done.

In an exercise, the error counts wherever it shows up: an `ft_strcpy` without the
terminator only trips in the `printf` of the exercise's `main.c`. That file is
proven, because the reference runs through it, in the same case, without an error.
Projects have no such proof, and there an error in the harness blames nobody.

A pass also says what it did not prove. Where a leak is no failure but the
statement allows `free`, as in `ft_list_remove_if`, the blocks left at the end
are counted against the reference's, and leaving more shows up under "not
checked". So does a machine without `libasan`, where nobody saw the memory.

## The ladder: from knowing nothing to knowing a lot

`packs/curriculum.toml` has **87 concepts** across six levels, from "what is a
terminal" to "serving many clients at once". Each concept declares prerequisites;
each exercise declares what it requires and what it teaches.

This also catches content errors. Three Python concepts were on the ladder
**with nothing to teach them** — declarable, but never earnable. A test walks the
four tracks from "I opened the terminal" and fails if any exercise is locked when
its turn comes.

A concept is mastered when you pass an item that teaches it, **or** when you
declare it — so those who already know do not have to repeat the basics. From
that you get, for free:

- someone starting from zero sees **one** next step: "what is a terminal";
- someone who declares their level jumps straight to what matters to them;
- "how do I get to serving HTTP?" answers with the ladder in study order: 29
  steps from zero, 5 for someone who has mastered the intermediate;
- an exercise above your level says what it requires and where to start — **and
  opens all the same**.

### Nothing is locked

**Any exercise opens at any time, from the very first launch.** The ladder is a
suggestion and serves to answer "what do I do now?"; never to answer "you
cannot".

There was a version with a locked screen in front of the exercise. It had an exit
(`f`, do it anyway) and was still wrong: a screen in front is a door, and someone
who came in to do a specific thing could not. The warning moved **inside** the
exercise, next to the statement:

```
  ↑ note     this usually comes after: pointers, malloc, strings. l opens the
             concept's page, k says you already know it — and nothing stops you
             from doing it now.
```

The mark in the listings is `↑` ("comes above where you are"), not a padlock: a
padlock would draw a wall where there is none.

`k` — and, outside the app, `ft42 declare makefile` or `ft42 declare
--level 2` — declares what you already know. The key says what it is going to
mark and waits for a `y`. It removes the warning, adjusts the
ladder and changes what `enter` suggests next. Declarations are saved, pull in
prerequisites (declaring pointers implies variables) and are undone with
`--forget`.

It is not cheating: what you declare does not count as earned in the numbers, and
an exercise done out of order is evaluated in exactly the same way.

**The library is always free.** The 228 pages are open from the first launch —
reading never depends on progress.

### The first question is the language

Whoever opens the tool for the first time picks the language before anything
else:

```
 ESCOLHE A LÍNGUA · CHOOSE YOUR LANGUAGE · CHOISIS TA LANGUE
  • 1  português  76/76 library pages · active
  · 2  English    76/76 library pages
  · 3  français   76/76 library pages
```

Once only: after choosing, the screen is **replaced** by the menu instead of
staying beneath it (otherwise `m` would come back here forever). You change it
whenever you want, through the menu's *Language* option.

Honesty: the **library** is in all three languages; the exercise **statements**
are in Portuguese. The screen says so.

### The start is a menu, not an exercise

The first version opened with "next" and **one** exercise. That exercise is
always the first unlocked one at the lowest level — shell — so whoever opened the
tool saw shell and nothing else. Now the start asks **what you want to do** and
lists everything; the guided path still exists, as **one** of the options:
`enter` takes you to the next exercise without deciding anything. The menu does
not reorganize with progress — only the counts change — because a menu that
changes shape forces you to relearn navigation at every step.

## The project testers, from the inside

`ft42 project` runs twelve phases over an **isolated copy**: deliverables, extra
files, norm, build, forbidden functions, prototypes, symbols, functions,
**memory**, program and cleanup.

A phase answers yes, no, "I could not see it" or "the subject does not ask for
it", and only the first gets a ✔. What was not seen goes into a list, written by
the engine from what ran and what the contract does not cover: a tool that is not
installed, an example whose output was compared with nothing, a rule that was not
run. If none of the phases that look at what the code does saw anything, the
verdict is "I could not evaluate it", however clean the rest is.

Whoever knows is the one who compares: the compiler says if two prototypes have
the same type, and `make` says which rules a Makefile has. The Makefile of a
Python project is not run by the evaluation, so `make` only reads it if reading
it cannot execute anything.

The idea that makes this possible is **the subject as data**. Each project
declares in a `subject.toml` its mandatory files, allowed functions, prototypes
and Makefile rules — and the report is the diff between the contract and reality.
That is where the hints about what is missing come from. The contract has a
`version`, because subjects change.

The five C contracts cover the **five different shapes** the Common Core projects
take, and each shape needed a new piece:

| Project | The shape | What it required |
|---|---|---|
| **libft** | a library | a harness with **all 43 functions** (34 mandatory + 9 bonus), each in its own process: an `ft_strdup` that crashes does not take the others' tests down with it |
| **ft_printf** | a variadic library | 70 cases compared with the real `printf` — output **and** return value |
| **push_swap** | a program | there is no right output: it is evaluated by **applying the operations** to the stack and checking it ends up sorted |
| **get_next_line** | no Makefile | `produces` optional; it runs with a `main` of ours and a reference, without `-D BUFFER_SIZE` and with five values, from 1 to 1,000,000: lines, end of file, invalid descriptors, a `read` that fails, an open pipe and leaks. An error in the bonus only warns |
| **Born2beroot** | a VM configuration | not evaluated from the outside: it generates a 38-check script to run **inside** the machine |

### Codexion — threads, with the log as oracle

Codexion (philosophers with dongles, cooldown and a `fifo`/`edf` scheduler) uses
the C engine — deliverables, norm, build, allowed functions — plus a
`verificar.py` that runs 12 simulations (and 7 invalid invocations) and reads the
log of each: the format, two dongles before compiling, neighbours never compiling
together, the cooldown, the burnout announced up to 10 ms later, the end when
everyone has compiled, invalid arguments refused, global variables (via `nm`) and
leaks (via valgrind). Timings depend on the machine, so tolerances are wide and a
burnout in a viable case is only a failure if it repeats.

### Inception — read from the outside, audited inside the VM

Inception has its own engine (`core/composeprojeto.py`, `linguagem = "docker"`)
that reads the repository without Docker: **credentials in git** (what a
`git add .` would carry — the subject fails you for it), `FROM` only
Alpine/Debian with a version and never `latest`, passwords in Dockerfiles,
`tail -f`/`sleep infinity`/`while true`/`bash` as the main process, the compose
(build, image named after the service, `restart`, network, named volumes under
`/home/<login>/data`, only nginx on 443), TLS only 1.2/1.3, the admin without
"admin", and the README with the four comparisons. What is only visible with the
stack running is left to `auditoria.sh`, inside the VM.

### The Python projects — 17 contracts

The Python modules (Growing Code to FuncMage) and the big projects (A-Maze-ing,
Fly-in, call me maybe, Pacman, RAG) have their own engine, `core/pyprojeto.py`,
with `linguagem = "python"` in the contract. The phases: deliverables (and where
the file is, if it is in the wrong folder), junk (`__pycache__`, venvs), syntax,
**allowed functions and modules read from the AST**, annotations and docstrings,
`flake8` and `mypy` (with the `make lint` flags), Makefile, README and
`.gitignore`, and **the subject's examples**.

The contracts came out of the subjects with `tools/ler_subject.py` (facts, never
the text) and `tools/contrato_py.py`. The rule is not to accuse correct code:

- an example only compares output word for word (`exato = true`) after being
  confirmed by hand to be deterministic — all of Growing Code is;
- when only part of the output is in the subject (what The Codex's functions
  return), that part is checked (`contem`) and the surrounding sentence is yours;
- numbers worked out from the example's arguments are compared as numbers
  (`numeros`): `1930` and `1930.0` are the same, and `4` is not in `42`;
- an example that only has to run says why in `tools/so_corre.tsv`;
- a traceback the subject asks for (`ft_alembic_4`, `ft_kaboom_1`) is not a
  failure;
- a `ModuleNotFoundError` for pandas or pydantic is the **environment's**, not
  yours;
- the mypy errors the subject triggers on purpose are warnings.

Each contract has a reference solution in the tests that must pass without a
single failure. A project's specific logic does not live in the core: if
`packs/projetos/<id>/verificar.py` exists, the pipeline calls it.

## Rules the engine enforces, each from a measured bug

- The target binary is deleted **before** compiling, and the compiler's exit code
  is always checked → the false PASS does not come back.
- `-Wall -Wextra -Werror -std=gnu17`. The `gnu17` is deliberate: the official
  subject declares callbacks as `int (*cmp)()`, and from C23 on `()` came to mean
  `(void)`, which left exercises failing to compile even in the reference.
- Comparison **always in separate processes**: `write()` is unbuffered and
  `printf` is buffered, so in the same process the blocks come out interleaved.
- Timeout kills the process **group**, not the subshell.
- Libraries go at the **end** of the link line. It is not cosmetic: the linker
  reads left to right, and a library before the sources is discarded.
- **No comparison against undefined behaviour.** `strncmp` is compared by
  **sign**, because the C standard only defines "less than, equal to or greater
  than zero"; and `is*`/`toupper`/`tolower` are compared with the **subject's
  definition**, because the libc with negative values is UB.
- What **git tracks** is what the moulinette sees: a `.o` ignored by `.gitignore`
  is not submitted.

## Terminal layout

**Everything fits from 40 to 120 columns.** A line that overflows is not just
ugly: the terminal wraps it itself and misaligns everything after it, which on an
exercise screen makes the diagnosis look like a different one. A test draws the
228 library pages, the exercise list and the whole changelog at four widths, and
fails if **one** line of prose overflows. **Code** lines are left out on purpose:
wrapping or cutting them breaks them, and some are literal program output that
shortening would make false.
