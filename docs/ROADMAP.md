# ft42 — Execution plan

Status on 2026-11-30: **225 tests passing**. Engine complete, 50 shell exercises,
a working CLI. Still missing: real navigation, three content packs, the library
and the project testers.

This document has three parts: **the navigation design** (the priority you set),
**the execution phases step by step**, and **the risk log** — everything that can
go wrong and how each thing is avoided.

---

## Part 1 — Navigation

### The problem with what exists today

The current CLI works but does not navigate. Concrete problems, measured by using
it:

| Problem | Consequence |
|---|---|
| `ft42 list` prints 50 lines at once | does not fit the screen, the start is lost |
| The menu has 5 options and no hierarchy | with 5 packs and the library, it does not scale |
| Inside an exercise you use `:hint`; in the menu you use numbers | two different grammars for the same tool |
| There is no "back" | leaving an exercise ends the whole session |
| There is no search | to find the pipes exercise you have to read all 50 |
| Nothing says where you are | after three screens, you lose the thread |

### The model: stack + fixed bar

Two rules that solve everything else:

1. **The person never has to memorize anything.** The valid keys are always
   visible at the bottom of the screen.
2. **The person is never stuck.** `b` (back) works on any screen, because
   navigation is a stack; `m` goes to the menu from any depth.

```
┌──────────────────────────────────────────────────────────────────────┐
│ ft42                                        level 2 · 23/50 · 00:14  │
│ home › shell › level 1 › 022 Remove duplicates                       │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  The file `votes.txt` has repeated names, in random order.           │
│                                                                      │
│  Print each name once, in alphabetical order.                        │
│                                                                      │
│  > sort votes.txt | uniq_                                            │
│                                                                      │
├──────────────────────────────────────────────────────────────────────┤
│ enter submit   h hint   s skip   l library   b back   ? help  q quit │
└──────────────────────────────────────────────────────────────────────┘
```

The top line says **who I am and how I'm doing**. The second says **where I am**.
The bottom says **what I can do here**. The middle is the content. This never
changes, on any screen.

### Keys: the same everywhere

| Key | On any screen |
|---|---|
| `enter` | the obvious action for this screen (continue, submit, open) |
| `b` | back one level |
| `m` | menu |
| `/` | search everything |
| `?` | help for the screen you are on |
| `q` | quit |
| `1`-`9` | pick from the visible list |
| `n` / `p` | next / previous page |

Nothing more. An exercise adds `e` (edit), `h` (hint), `s` (skip), `l` (library)
and `k` (I know this), and those appear on the bar only on that screen. Each
letter is the initial of the English word, the same in the three languages, and
`ui/keys.py` is the only place where it is written.

Until version 2.0.0 they were Portuguese initials: `v`, `i`, `a`, `p` (hint), `s`
(solution), `b` (library), `j` and `l` (skip). The dated notes further down keep
the ones of their time.

### The screens

```
home
├── continue            ← enter: goes straight to the next exercise
├── tracks
│   ├── shell            50 exercises
│   ├── makefile         50 exercises      (phase 2)
│   ├── exams            rank 02–06         (phase 4)
│   └── projects         libft, printf, …   (phase 5)
├── library             browsable by concept   (phase 3)
├── progress            ladder + where you stumble
└── settings            language, declared level, isolation
```

Inside a track: a paginated list of 12, with filters (`all`, `to do`, `failed`,
`by level`). Inside an exercise: the statement and the answer.

### The decision that matters most for ease

**`enter` at home solves the common case with not a single decision.** Someone
who opens ft42 to practise hits `enter` and is working. The menus exist for
whoever wants to choose, not to force a choice.

### What needs building

| # | Piece | What it does |
|---|---|---|
| 1.1 | `ui/screen.py` | header, breadcrumbs, key bar, frame, width |
| 1.2 | `ui/keys.py` | single key table; a key can only have one meaning |
| 1.3 | `ui/nav.py` | navigation stack: `push`, `pop`, `home` |
| 1.4 | `ui/paginate.py` | lists of any size in pages |
| 1.5 | `ui/search.py` | single index of exercises, concepts and pages |
| 1.6 | `ui/screens/*.py` | one file per screen, all with the same signature |
| 1.7 | rewrite `cli.py` | becomes just the launcher and the routing |
| 1.8 | navigation tests | invariants: no dead ends, consistent keys, widths |

---

## Part 2 — Execution phases

Each phase ends with something usable. No phase leaves the project worse than it
was.

### Phase 1 — Navigation (completed 2026-11-30)

**Why first:** three packs and a library on top of the current navigation make it
unusable, and rewriting it later forces redoing all the screens.

**Steps:**

1. `ui/screen.py` with real width measurement (not `len()` — emoji and accents
   take more than one column).
2. `ui/keys.py` with the table, and a test that fails if two actions on the same
   screen share a key.
3. `ui/nav.py` with the stack, and a test that, starting from each screen, reaches
   home with `b` alone.
4. `ui/paginate.py`, and the list of 50 becomes 12 per page.
5. `ui/search.py` over the 50 exercises and 79 concepts; `/pipe` finds it.
6. The screens, one by one, from home to the leaves.
7. `cli.py` reduced to a launcher.
8. Tests at 40, 80 and 200 columns, with and without colour.

**Done when:** someone who has never seen the tool reaches an exercise, fails,
asks for a hint, goes to the library, comes back and solves it — with no
instructions and without memorizing keys.

**Done.** `ui/screen.py` (real width, colours, frame, emphasis), `ui/keys.py`
(single table with a collision test), `ui/nav.py` (stack), `ui/paginate.py`,
`ui/search.py` (accent-insensitive and by word prefix), `ui/screens.py` (9
screens) and `app.py` (single loop). `cli.py` dropped from 491 lines of
everything-mixed to 200 of launch and routing. **291 tests.**

Four bugs caught by the tests themselves and by the walkthrough:
- the listing was one column off (it subtracted 4 instead of 5 from the line
  template);
- the key bar split into two halves and still overflowed at 40 columns — it now
  packs into as many lines as needed, because a key cut off is a key the person
  has to memorize;
- search did not find word prefixes: `redirec` did not find "redirecionar", and
  whoever does not know the exact form is exactly who needs it;
- **the exercise had two invisible modes**: you had to press enter and only then
  type. In a walkthrough, `ls` — a valid answer to exercise 002 — was read as an
  unknown key. Now what you type **is** the answer; only a single character counts
  as a key, and no shell command is a single letter.

### Phase 2 — Makefile pack (completed 2026-11-30)

**Steps:**

1. `core/makeex.py`: the same oracle evaluation, but what is compared is the
   effect of running `make` — generated files, compilation order, selective
   recompilation, `clean`/`fclean`/`re`, and whether it *relinks*.
2. The 50, in four thematic files:
   - 001–012 level 1: first target, dependencies, `all`, variables
   - 013–026 level 2: `.o` from `.c`, `clean`, `fclean`, `re`, `.PHONY`
   - 027–042 level 3: automatic rules, `$@`/`$<`/`$^`, wildcards, subfolders
   - 043–050 level 3: static libraries, recursion, flags, common mistakes
3. Test: each reference solution passes; each typical wrong answer fails.
4. Wire in the `makefile`, `makefile-variaveis` and `biblioteca-estatica`
   concepts already in the curriculum.

**Done when:** doing the 50 masters the three Makefile concepts and a libft
Makefile written from scratch passes on the first try.

**Done.** `core/makeex.py` compares the **transcript** of a command sequence —
for each step, the exit code and which files were born, changed or vanished.
Comparing `make`'s output would not work: the compile lines depend on the flags
and two correct solutions print different things. The transcript covers relink,
selective recompilation and `clean`/`fclean`/`re` all at once.

50 exercises in 4 files (12 level 1, 14 level 2, 24 level 3), 11 new concepts on
the ladder, and the screens generalized to serve any track without knowing which.
**366 tests.**

Three findings while building:
- exercise 004 **did not test its own lesson**: a target with no dependencies
  also does not relink, and the real problem is never recompiling when the source
  changes. The case now touches the source and requires the recompilation;
- the concept chain was inverted — `makefile` came before variables, which left
  exercise 032 requiring the concept it itself teaches. The order now follows the
  teaching order: variables → automatic → pattern → project;
- indentation with spaces got its own verdict, because make's message
  (`missing separator`) says nothing about tabs.

### Phase 3 — Library (completed 2026-11-30) (Portuguese done 2026-11-30; en and fr pending)

The biggest piece, and the only one that is content writing instead of
engineering.

**Steps:**

1. `core/library.py`: markdown pages, one per concept, resolved by language with
   a fallback to Portuguese when the translation is missing.
2. Structure: `packs/library/<concept>.<language>.md`.
3. Write the pages **pulled by the exercises**: only the page an exercise already
   references is born. Theory nobody uses is never written.
4. A library screen browsable by the concept ladder, with `b` jumping from the
   exercise to the right page.
5. A parity test: if `x.pt.md` exists, the section titles must match `x.en.md`
   and `x.fr.md` — otherwise the translations diverge silently.
6. Translation in two waves: first the 79 concepts in Portuguese, then en and fr.

**Done when:** any failed exercise has a page that explains it, and the person
does not need to open the browser.

**First wave done.** `core/library.py`, `ui/screens.py` with `LibraryIndex` and
`LibraryPage`, the `b` key jumping from the exercise to the right page, and the
commands `ft42 read <concept>` and `ft42 language <pt|en|fr>`.

**37 pages in Portuguese, ~15,000 words.** The coverage is exact: the 100
exercises reference 26 concepts and, with the prerequisites, 37 — and those are
exactly the ones with a page. Two tests hold both ends: no pulled page is
missing, and no page exists without an exercise that pulls it. It is what keeps
the library from growing without end.

Portuguese is the fallback language: a missing translation shows the Portuguese
page with a warning, instead of an empty screen.

**Missing:** the English and French translations (74 pages). The mechanism is
ready and tested — `coverage()` already reports `en` and `fr` at zero, and the
parity test catches a section lost in a translation.

**Ordering decision:** the second wave moves to after phases 4, 5 and 7. The
reason is that those phases add exercises that pull new concepts, hence new pages
— translating before would be translating twice. We translate once, when the set
of pages is stable.

### Phase 4 — Exams (completed 2026-11-30, including the timed mode)

**Steps:**

1. Import the 76 exercises from the already-fixed fork in
   `~/Documents/42_examshell`.
2. Convert the `tester.sh` scripts to ft42's case format, reusing the work from
   examshell's Phase 1 (verified compilation, signals, timeout).
3. Add the timed mode, as in the real exam.
4. Mark the extra exercises as optional, with a filter in the list.

**Done.** `core/cex.py` (the C oracle), `core/cpack.py`, and
`tools/importar_exames.py`, kept for reimporting when the upstream adds exercises.

**70 exercises, 439 test cases.** All the statements and most of the solutions,
test programs and cases were imported. They are included with an authorisation
that is for ft42 only, and remain the work of their authors (see
[NOTICE](../NOTICE)). The original `tester.sh` was discarded, because it was
precisely the wrong part: it did not check compilation, dropped stderr and did
not tell a crash from empty output. Five exercises were left out for lacking a
reference solution (`scanf`, `bigint`, `vect2`, `polyset`, `mini_db`) — without a
reference there is no oracle.

A check for **forbidden functions** via `nm -u` was added, which examshell never
did, and six new library pages about pointers and memory, which the exams started
to pull (43 pages in total).

Four findings, two of them structural:

- **the exams were locked forever.** They required C concepts no track taught, and
  the Makefile track required `compilar` with nobody teaching it — each pack's
  tests masked it because they declared the concept before starting. Now the exams
  **teach** the C they exercise, and there is a test that walks the three tracks
  starting only from "I opened the terminal";
- **the blank line cannot submit a code file.** The 42 Norm requires a blank line
  after declarations, and the first version submitted three lines of an
  eight-line function. The terminator became a lone `.`;
- `Allowed functions:` **empty** in a subject means "no external function", the
  strictest case. Treating it as "no check" let a `return (strlen(s));` through
  inside `ft_strlen`;
- the compiler replaces `printf("x\n")` with `puts` and `printf("%c")` with
  `putchar`, and the check accused the student of using something they never wrote
  — in 10 of the 70. The allowed set became the union of the subject's list with
  what the reference itself uses.

**Timed mode done.** `ft42 exam --minutes 180 --rank 02` starts a session with a
clock in the header; when time runs out the session ends, as in the real exam,
and progress is saved. Practising without a clock trains the wrong part: knowing
how to solve an exercise in twenty minutes is different from knowing how to solve
it.

**Step 4 does not apply.** Marking the extra exercises as optional assumes we
added exercises beyond examshell's — and we did not. The track's `f` filter
already separates to-do, failed and done.

### Phase 5 — Project testers (completed 2026-11-30) (pipeline and libft done 2026-11-30)

Ordered by your path, not by difficulty:

1. **push_swap** — you already have a good tester; it is integration.
2. **libft** — own corpus, function by function, with attribution protecting you.
3. **ft_printf** — separate processes, already solved in the engine.
4. **get_next_line** — where most people leak memory.
5. **Born2beroot** — checklist audit inside the VM.
6. Rank 02 onwards, as you get there.

**Pipeline and libft contract done.** `core/project.py` with six phases —
deliverables, extra files, norm, build, forbidden functions, prototypes and
cleanup — and `packs/projetos/libft/subject.toml` with the 34 mandatory
prototypes and the 9 bonus ones. Command: `ft42 projeto [folder]`.

The idea that makes this possible is **the subject as data**: the report is the
diff between the contract and reality, and that is where the hints come from. The
contract has a `version`, because subjects change and the report has to say which
version it evaluated against.

**It runs over your real Libft and catches five things**, including the bug that
motivated this phase: `unsigned int ft_lstsize` when the subject asks for `int`.
norminette catches the misalignment but not the type, and the moulinette rejects
it. It also catches an old submission copy inside the project and 31 code files in
hidden folders — which the moulinette would clone.

Tested on the three classmates' libfts in `Adm/`, without touching them.

Five bugs of mine caught by running against real code:

- in a `.a`, `nm -u` lists what is missing in **each member**, and a member may
  need something another member of the same archive defines. Without subtracting
  what the archive defines, the report accused the student of using 11 forbidden
  functions that were their own;
- the prototypes' regex used `DOTALL` and swallowed the whole header as if it were
  a single prototype;
- bonus prototypes were ignored without a `bonus` rule — and that is how
  `ft_lstsize` passed unseen. They are now checked when **declared**;
- norminette prints only the base name, so two `libft.h` in different folders
  appeared as the same and the errors added up: it said 41 errors in a file that
  has 1;
- the forbidden-files check looked at the copy, and the sandbox drops `.o` and
  `.a` by design. It now looks at the original.

**Functional corpus done for 15 functions.** `packs/projetos/libft/harness/` with
`ft42.h` (comparison macros) and a `teste_<name>.c` per function. Each function
runs in **its own process**: an `ft_strdup` that crashes cannot take the other
42's tests down with it.

Two decisions worth recording:

- **`MESMO_SINAL` and not `IGUAL_INT` for `ft_strncmp` and `ft_memcmp`.** The C
  standard only says "less than, equal to or greater than zero", and the exact
  value varies between implementations. Requiring the exact value fails correct
  code — and it is a mistake several community testers make;
- **own references for the BSD functions.** `strnstr` does not exist in glibc, and
  libbsd is not on every machine. Each test carries its reference, written from the
  subject's description — there is a test that fails if any goes back to depending
  on `<bsd/string.h>`.

Validated against the real Libft: **the 15 pass**. And validated in reverse, with
the three classic mistakes written on purpose — `strlcpy` returning the copied
length instead of the source length, `strncmp` comparing as signed `char`, and
`memmove` ignoring overlap. All three are caught with the case, the expected and
the obtained.

A bug of mine caught here, and it is ironic: `compile_c` put the library
**before** the sources, and the linker discarded it — exactly the mistake the
`biblioteca-estatica.pt.md` page explains. `undefined reference to ft_strlen` with
the `libft.a` on the command line.

**The libft's 34 mandatory functions have a test**, and the 34 pass against the
real Libft. Contracts written for **libft, ft_printf and push_swap**.

A couple more lessons about what is **not** compared:

- the libc `is*`, `toupper` and `tolower` functions with **negative** values are
  undefined behaviour — glibc indexes a table and returns anything. Comparing
  against that failed correct code in 127 of 384 cases. The reference has to be the
  subject's definition, and there is a test that fails if any of these goes back to
  including `<ctype.h>`;
- the forbidden-files check now counts only what **git tracks**. A `.o` on disk but
  ignored by `.gitignore` is not submitted, and accusing it is a false positive —
  it happened with ft_printf and push_swap;
- the project-copy detection now requires more than one file for the match to
  count: with a contract that only asks for `Makefile`, push_swap gave six false
  positives from its test subfolders.

Result on the three real projects: the **ft_printf in `entregavel/` passes with no
blockers**, the libft has five genuine findings, and push_swap has norm errors in
its own test files — which are in the repository and the moulinette would see.

**libft bonus and get_next_line done.** The libft's 43 functions have a test — 34
mandatory and 9 bonus — and the 43 pass against the real Libft. The bonus ones are
optional: their absence generates no hint.

The contract's `produces` became **optional**, for get_next_line, which carries no
Makefile: the moulinette joins the sources to a `main` of its own and compiles
with `-D BUFFER_SIZE=n`. The contract declares the sources and five `BUFFER_SIZE`
values, from 1 to 1,000,000 — that is where the bugs hide, and there is a test
that proves a `[BUFFER_SIZE - 2]` passes with 42 and fails with 1.

Two more bugs of mine:

- **`cc -c a.c b.c -o something` is invalid** — you cannot give `-o` with `-c` and
  several files, and the first version reported "does not compile" on correct code.
  It now compiles one object per source;
- the `ft_lstmap` test required an `f` returning NULL to be an error. **The subject
  does not say it is**, and a NULL content is valid — `ft_lstnew` itself accepts
  it. It failed correct code, and it is the third time the same lesson appears: do
  not compare against behaviour the standard does not define. The path the subject
  really implies — `malloc` failing partway — would require interposing `malloc`,
  and that is documented in the test as a limitation.

**ft_printf functional tests done.** 70 cases that compare the output **and** the
return value with the real `printf`, covering the nine mandatory conversions,
`INT_MIN`, `UINT_MAX`, `%s` with NULL and `%p`.

The harness infrastructure (`ft42.h`, `main.c`) moved to
`packs/projetos/comum/`, shared by all projects — it used to be duplicated, and
there is a test that fails if any project duplicates it again.

The `CAPTURA_STDOUT` macro exists because of the first trap we measured in this
project: `printf` accumulates in a buffer and `write` does not, so without a
`fflush` between the two sides the blocks come out interleaved and the comparison
gives a false negative.

Your ft_printf in `entregavel/` **passes the 70 cases**. And validated in
reverse: an `ft_print_char` returning 0 instead of 1 loses the counter in 6 cases,
and an `ft_print_nbr` negating `INT_MIN` prints `-18446744071562067968`.

Two implementation notes:

- the harness compiles with `-Wno-format-overflow`, because the compiler refuses
  `printf("%s", NULL)` — it is undefined behaviour by the standard, but the
  moulinette tests it and glibc prints `(null)`. The flag is **only for the
  harness**; the student's code is still compiled with full `-Wall -Wextra
  -Werror`;
- a test file whose name is not a subject function (like `teste_ft_printf_ptr.c`)
  groups cases and always runs, instead of generating the "not in your project"
  hint.

**push_swap checker done.** A project that produces a **program** is not verified
function by function: push_swap is evaluated by **applying the operations it
prints** to the initial stack and checking it ends up sorted, with stack B empty.
It is the only possible oracle, because there is no single right output — there
are many valid sequences for the same input.

That logic is specific to each project and does not belong in the core, so there
is now an extension mechanism: if `packs/projetos/<id>/verificar.py` exists with a
`verificar(binario, report)` function, the pipeline calls it. It is optional, and
a project without it is unaffected.

There are 23 cases: valid inputs from 1 to 500 numbers, invalid inputs
(non-number, duplicate, out of `int` range, sign only, empty), and the no-argument
case. It checks for `Error` **on stderr** and an empty stdout, which is where many
people slip.

Your push_swap **passes the 23**. Validated in reverse with a program that always
prints `sa sa`: 23 findings.

**Born2beroot done, and it is the most different shape of all:** there is no code
to compile. What is evaluated is the **configuration of a virtual machine**, and
that configuration is not in the folder — it is inside the VM.

So the contract declares `audit_only`, and instead of running a pipeline that does
not apply (which would return an empty report, read as "all good"), ft42 says what
needs doing and generates an audit script to run **inside** the VM: `ft42 projeto
--auditoria`.

The script checks 38 things — distribution, no graphical environment, LVM, SSH on
4242, no root over SSH, UFW, the eleven password-policy rules, the `sudo` and
`user42` groups, the seven sudo rules, and the ten `monitoring.sh` fields — and it
has a section **"what this script cannot check"**, because an audit that does not
tell "it is right" from "I do not know" lies.

Two details worth the trouble:

- the contract gained `detect_files`: files that **identify** the project without
  being mandatory. Without it, a folder missing precisely the `signature.txt` gave
  "I did not recognize any project" instead of "the signature.txt is missing",
  which is the useful thing to say;
- the search for `monitoring.sh` was a `find /`, which caught any `monitoring.sh`
  in `/tmp` and took seconds on a VM. It now looks first in the crontab, which is
  where it has to be scheduled: 0.17 s.

There is a test that runs the script on this machine — which is **not** a
Born2beroot VM — and requires it to reach the end and say what is missing, instead
of bursting partway. An audit script that bursts is worse than none.

**Phase 5 is complete:** five contracts, the five different shapes the Common Core
projects take.

### Phase 6 — Python  *(engine done; the project names are missing)*

**The engine did not depend on your answer, and it is done.** What is missing is
only the layer that needs to know *which* projects.

This came from something I found while measuring: the three Python concepts were
on the ladder **with nothing to teach them**. Declarable, but never earnable —
dead ends, the same class of structural bug the exams had. Closing them does not
need to know the projects: it needs to teach the language.

**`core/pyex.py`**, the oracle, with three differences from the C one that come
from the language:

- **there is no compilation, but there is syntax.** It is checked with `ast.parse`
  before running, to tell "not valid Python" from "runs and gives the wrong
  result" — and without running the file, which with an `input()` would block;
- **forbidden imports are checked with the `ast`, not with regular expressions.** A
  `grep` for `import json` catches the word in a comment and in a string, and does
  **not** catch `from json import loads` nor `__import__("json")`. There is a test
  with the ten cases, including the three a `grep` would get wrong;
- **stderr is compared by empty or non-empty**, not by text: the error messages are
  the writer's choice, and requiring the exact phrase turned the exercise into a
  guessing game. But *having* or *not having* a message is part of the contract.

**Ten exercises** that teach the three concepts, 39 cases, and **nine library
pages** (3 concepts × 3 languages), because the invariant "only the page an
exercise references is born" forces it — and `doctor` caught it.

That is 180 exercises and four tracks.

Three bugs of mine, all caught by **walking the track in the real app** and none
by the tests I had written:

1. **`python/007` required the concept it itself teaches** — locked forever.
   Exactly the exams' bug, repeated in a new pack. There is now a test that checks,
   exercise by exercise, that nothing requires what nothing before it taught;
2. **`level` was an `int` and not a `Level`.** The screens do
   `exercise.level.value`, and this burst on opening the exercise. The tests did not
   catch it because `Level.BASE <= 4` is true for an `int`;
3. **`reveal_after` was missing.** The first submitted exercise burst with
   `AttributeError` inside `guidance_for`. There is now a test that **compares the
   fields** of `PyExercise` with those of `CExercise` and fails if the new track does
   not meet the same contract.

And a fourth, which came from before and only surfaced now: **the "the answer is a
whole file" decision was a list of track prefixes** (`exame/`, `make/`). Python was
not on the list, and each line of the answer was submitted as if it were a complete
program. It now decides by **having a `filename`**, which is the real invariant —
and `MakeExercise` gained `filename = "Makefile"`, which is simply true. The next
track does not need to be added to any list.

**Two navigation fixes** that surfaced because of this, and that apply to the whole
tool:

- **the list and changelog lines did not wrap.** `canvas.raw` writes what it is
  given, and as soon as the descriptions grew they overflowed at any width. There
  is now a `canvas.entry(label, text)` that reflows the text in the remaining space
  and aligns the continuation beneath the first line. And an **unbreakable** word
  larger than that space is cut, because `reflow` let it through and a line that
  overflows breaks the alignment of everything after it — with
  `020-search_and_replace` in a list at 40 columns that was exactly what happened;
- **the padlock appeared twice** on the same listing line, and the one at the end
  did not even align to a column.

There is a test that draws the list of 180 exercises and the whole changelog at 40,
60, 80 and 120 columns and fails if **one** line overflows.

**Eight tests failed when adding the track**, and what failed says more than the
track itself:

- **two tests opened the menu by number.** A fourth track came in, the numbering
  shifted, and the two started opening the wrong thing — without the number ceasing
  to exist, which is the worst way for a test to fail. They now derive the position
  from `len(TRACK_SPECS)`;
- **three fixed counts** (43 pages, 170 exercises). They now derive from the
  content, to check the invariant instead of a number;
- **the fixture that computes "what the exercises pull" did not load the new
  pack**, and the three Python pages looked orphaned;
- **and a genuine failure:** `struct` entered the pulled concepts and has no page.
  The cause was a wrong declaration of mine — `python-base` said it depended on
  `struct`, and **Python has no structs**. The conceptual bridge to its data
  structures is the `array` (→ list) and the `string`. It was there out of inertia,
  and it was the "everything pulled has a page" invariant that caught it.

The lesson is not about Python: **seven of the eight tests failed by fixing a
number or a position instead of checking an invariant.** All now derive from the
content, and a new track no longer forces editing them.

### The projects were hidden

Walking the menu at the end, I found this: the **Projects** entry said "to be
built". The five contracts were ready and working — and only reachable by whoever
already knew the `ft42 projeto` command exists.

In a tool whose first declared priority is navigation, a part that only exists if
you already know it exists does not count. The projects became a real menu entry,
with a screen that shows the five contracts, **each one's shape** (library,
program, no Makefile, audit on a VM) and the two commands used.

The `PLANNED` list ended up empty, and the test that checked it now injects an
entry: what is checked is the mechanism of announcing what is missing, not today's
content.

### And the help was lying

On the same walkthrough: the help screen said a multi-line answer is submitted
**with a blank line**. That has not been true since I changed the terminator to a
lone `.` — precisely because the 42 Norm requires a blank line after declarations,
and with the blank line submitting, three lines of an eight-line function went in.

The help kept saying the wrong key all that time, and **help that says the wrong
key is worse than none**: it sends the person to look for the problem in their own
code.

Two more things on the same screen:

- `enter` **appeared twice** — once with the name the screen gives it (`continue`,
  `write`) and once on the generic line after;
- **"the last six work on any screen"** was a hand-written number. It is derived
  from the key table, because a change to the table made the sentence false without
  anything failing.

### Nothing overflows, at any width

Walking the whole tool at 40, 60, 80 and 120 columns I found **42 lines** that ran
past the margin. A line that overflows is not just ugly: the terminal wraps it
itself and **misaligns everything after it**, which on an exercise screen makes the
diagnosis look like a different one.

Five causes, and each needed a piece:

| where | what it was | what it is |
|---|---|---|
| level bars | `ljust(18)` and 12 fixed cells, 41 columns | `canvas.meter()`, which shrinks the label and the bar |
| the library status line | three segments with fixed spaces | `canvas.segments()`, which drops what does not fit |
| the `doctor` list | `{tool:<12}` and the reason beside it | `canvas.entry()`, which wraps with a hanging indent |
| section and page titles | `reflow` leaves them intact on purpose | they wrap once we know they are titles |
| numbered and bulleted lists | passed through intact | they wrap with a **hanging indent**, so a three-line item does not look like three items |

And the **tables**, which are half the pages' value:

- **when they fit**, they are now aligned in columns and **without the pipes** —
  they were raw markdown showing on the screen;
- **when they do not fit**, each line becomes the first field and, beneath it and
  indented, the explanation. A table does not reflow like prose (the columns lose
  their meaning), but nothing of the content is lost;
- a header of empty cells (`| | |`) stopped printing a blank line pretending to be
  a title.

**Italic** is now rendered: the pages use it for technical terms (`*globbing*`,
`*double free*`) and the asterisks showed raw. And the emphasis is rendered
**before** measuring the table — it used to measure the text with the `*` and each
line with an italic term ended up two characters out of alignment.

**The code is left out, on purpose.** Wrapping or cutting it breaks it, and some
lines are literal program output (`make: *** No rule to make target…`) that
shortening would make false. Ten gratuitously long code lines — comments pushed to
the right — were shortened in all three languages; the 85 that remain are real code
and output.

There is a test that draws **the 138 pages at four widths** and fails if a line of
prose overflows.

**What is missing, and only this:** the Python project contracts. It needs you to
tell me which they are. The rest of the toolchain (`pytest` is installed; `ruff`
and `mypy` are not on this machine) wires in the same way as `norminette`.

### Phase 7 — Finishing (completed 2026-11-30)

1. `ft42 --versao` and a changelog.
2. A one-line installer, with the alias.
3. A non-interactive `--ci` mode, for automation.
4. An integrity check: `ft42 doctor --conteudo` validates all the packs.

---

## Part 3 — Risks: everything that can go wrong

Here is what you asked for: the possibilities, and how each is avoided. Risks
marked **measured** have already happened on this machine.

### Navigation and interface

| # | Risk | How it is avoided |
|---|---|---|
| N1 | Dead end: a screen you cannot come back from | Navigation stack, and a test that from each screen reaches home with `b` alone |
| N2 | The same key with two meanings on different screens | A single table in `ui/keys.py`, with a collision test |
| N3 | A narrow or resized terminal breaks the frame | Measure the width on every draw; minimum 40 columns; tests at 40/80/200 |
| N4 | **measured** Accents and emoji misalign the columns | Measure display width, not `len()`; an ASCII alternative when the terminal does not support it |
| N5 | No colour (pipe, `NO_COLOR`, poor terminal) becomes unreadable | Already solved and tested; never use colour as the only difference |
| N6 | 50 items do not fit the screen | Pagination of 12 + `/` search |
| N7 | Ctrl+C partway loses the attempt | The attempt is recorded before showing the verdict; SQLite with WAL |
| N8 | Someone who types without accents finds nothing in search | Normalize accents on indexing and on querying |
| N9 | The person does not know what to do when they arrive | `enter` at home goes straight to the next exercise, no decisions |

### Security

| # | Risk | How it is avoided |
|---|---|---|
| S1 | **measured and fixed** An answer deleted files outside the sandbox | `bwrap` with a read-only system and only the working folder writable; a canary in a test |
| S2 | **measured and fixed** `$HOME` pointed at the real home folder; `rm -rf ~` destroyed work | `HOME` and `TMPDIR` now point at the sandbox in both modes |
| S3 | A machine without `bwrap` is unprotected | A degraded mode that refuses destructive patterns, **and says it is not a security boundary**; `doctor` warns and tells you to install it |
| S4 | The pattern filter refuses valid answers | 13 normal answers and the 50 reference solutions tested against the filter |
| S5 | A fork bomb freezes the machine | Pattern refused; `--unshare-all` gives its own pid namespace; at most 1024 processes in the box; the timeout kills them all |
| S6 | An answer fills the disk | Short timeout; the sandbox is always deleted; consider a quota in Phase 7 |
| S7 | An answer goes to the internet | `--unshare-all` cuts the network |
| S8 | Someone publishes the repository with the progress inside | Progress lives in `~/.ft42/`, never in the repository |

### Content

| # | Risk | How it is avoided |
|---|---|---|
| C1 | **measured in examshell** An impossible exercise because a file the statement promises is missing | Test: the reference solution always passes; if the setup is incomplete, it fails here and not on the student |
| C2 | **measured in examshell** The reference stops compiling with a new compiler | `-std=gnu17` fixed; the tests run the reference on every exercise |
| C3 | **measured in examshell** Statements copied from the wrong exercise | Each exercise has its own cases, and typical wrong answers are tested |
| C4 | Difficulty out of order | A per-level monotonicity test, already active |
| C5 | A thin explanation that teaches nothing | A minimum of 80 characters in a test; but real quality only shows in use — hence your usage is part of the plan |
| C6 | Translations diverge (pt updated, en and fr not) | A section-parity test across the three languages |
| C7 | Content drifts from the engine after a change | Schema validation on loading, with the exercise id in the message |
| C8 | The library grows without end and is never done | Only the page an exercise references is born |
| C9 | An exercise depends on a tool the machine does not have | `doctor` checks; the exercise declares what it needs and is skipped with an explanation |

### Engine

| # | Risk | How it is avoided |
|---|---|---|
| M1 | **measured and fixed** False PASS from a stale binary | The target is deleted before compiling; a regression test |
| M2 | **measured and fixed** False FAIL from the harness's own leak | `core/attribution.py` with the real LeakSanitizer output in a test |
| M3 | **measured and fixed** Comparing output with different buffers gives a false negative | Always in separate processes |
| M4 | **measured and fixed** An absolute path in the output differs between the two sides | Both run sequentially on the same path |
| M5 | **measured and fixed** A non-zero output from the reference treated as a broken exercise | Only a crash or timeout counts; a `grep` with no match is normal |
| M6 | A locale or tool version changes the result | A fixed environment (`LC_ALL=C`); `doctor` shows versions |
| M7 | A short timeout on a slow machine | Configurable per exercise and by variable; measure before fixing |
| M8 | A hung process survives the timeout | Kill the group, not the child; a test with a grandchild writing to a file |
| M9 | A corrupted progress database | SQLite with WAL; never write in the middle of a transaction |
| M10 | A different Python version | Declare 3.10+ and refuse older ones at start; `tomllib` only comes with 3.11, so 3.10 uses the bundled `tomli`; `doctor` shows the version |

### Project

| # | Risk | How it is avoided |
|---|---|---|
| P1 | Infinite scope and it never ends | Seven phases, each usable on its own; none needs the next |
| P2 | Maintenance alone becomes unsustainable | Content as data, not code; 225 tests as a net |
| P3 | Phases 3 and 5 are long and demotivate | Both deliver in pieces: each page and each tester is worth something on its own |
| P4 | Unknown Python projects block Phase 6 | Isolated at the end; nothing depends on it |
| P5 | Updates to the original examshell conflict with the fork | Decide the policy before Phase 4: either follow upstream, or own the fork |
| P6 | Losing work by not committing | **closed.** The examshell fork is at `9b2f537` with a clean tree, and ft42 has 16 commits |

---

## Improvements after the plan

With the plan walked, I audited the tool against the **four requirements declared
at the start** — functional correctness, memory safety, 42 Norm and benchmark. Two
were wired in; two were not.

### Memory safety was verified nowhere

It was the biggest hole. The sanitizer flags existed in `runner.SANITIZE`, the
module that assigns blame existed with 271 lines and passing tests, and **nothing
called either**. `Severity.LEAK` was only produced inside the module nobody used.
The pipeline merely told the student to run the sanitizer themselves.

There is now a `memory` phase that recompiles the harness with
`-fsanitize=address,undefined`, **recompiling the student's sources** (the
already-built `.a` is not instrumentable), and passes the output through the
`Attributor`.

### A leak follows ownership, not access

Running the phase for the first time against the real Libft, I caught two things.

**The first was mine:** `teste_ft_lstmap.c` passed `NULL` as `del` to
`ft_lstclear`. The subject does not define that case, and the repository's
implementation does `if (!lst || !del) return;` — which frees nothing. The harness
leaked, and the sanitizer reported the leak in the student's `ft_lstnew`:
**francinette's false FAIL, reproduced by me**, with the same shape and for the
same reason.

**The second was the attribution rule.** "Blame the innermost frame" is right for
an **error** — whoever dereferenced the pointer is the one who did it. For a
**leak** it is the other way around: `ft_strdup` exists *to* allocate, and what it
does is hand ownership to the caller.

    malloc ← ft_strdup(student) ← test(harness)

This stack is the same in two cases: the test did not free what it received, or
`ft_strdup` lost memory inside. **The stack does not tell them apart.**

I followed ownership — and the phase stopped catching a real sabotage (a lost
`malloc(32)` inside `ft_strdup` started coming out as the harness's fault). Trading
a false positive for a false negative is not a solution.

**The resolution is a verified premise.** If the harness always frees what it
receives, the first case does not exist and what remains is the student. That is
not an assumption: the harness is ours, and there is now a test that runs it whole
against the real Libft and fails if **one** leak appears. It is that test that makes
`trust_harness=True` legitimate — and with `False`, for someone else's harness, we
go back to following ownership and, when in doubt, blaming nobody.

Validated in both directions: the repository's Libft gives **zero** memory
findings and 43/43 functions; an `ft_strdup` that loses 32 bytes inside is caught
and attributed to the student.

### And the 70 exams did not check memory either

The same hole, elsewhere. There is now a sanitizer pass that runs **after** all the
cases pass — it is not worth sanitizing code already known to give the wrong
output.

And it catches what matters: **`malloc(strlen(s))` without the `+1`**, bug #1 of
the libft and the exams. It gives the right output (the `'\0'` written in the extra
byte almost always belongs to something else in the same program) and does not
crash — it passed the 17 `ft_strdup` cases without a single complaint. On the
moulinette, that byte belongs to something else.

And when checking that the 70 references still passed — **two failed**, which is the
check that matters, because a reference that fails its own test would fail whoever
gets it right:

- the `ft_split` `main.c` reads past the array it receives;
- the `sandbox` bursts **on purpose**, because the exercise is to detect that a
  function bursts.

Both in the exercise's `main.c`, and both attributed to the student, because the
classification was by **directory** and the answer and the `main.c` live in the
same folder. Two fixes:

1. the `Attributor` gained `harness_files` — **the name beats the directory**,
   which is the only way to separate two files the compilation places side by side;
2. the pass became **differential**: the sanitizer is run on the reference too and
   what it produces is subtracted. A finding the reference also has is of the
   exercise's nature, not the student's code. It is the same principle as the rest
   of ft42 — never a hand-written expectation, always the difference against a
   reference in the same environment.

After this: **0 of 70 references fail**, and the `malloc` without the `+1` is still
caught.

### And then the time bill had to be paid

The sanitizer pass quadrupled the suite: **200s to 800s**. It compiled and ran
everything twice under ASan, per exercise.

Two measures, neither weakening detection:

- **the reference only runs if the student has findings.** If there is nothing to
  subtract, there is nothing to subtract — and the common case is clean code. This
  alone removed half the cost;
- **the student's sources compile once**, in the projects' memory phase. The first
  version recompiled them for each of the libft's 43 tests, and the evaluation took
  **67 seconds instead of 15**. In a tool run before every submission, that is time
  paid many times over.

There is a test that measures the libft evaluation and fails if it goes past 45
seconds — what is pinned is the order of magnitude, not the number.

### Dead code, and what it hides

I looked for public functions defined and never referenced: **six**. Four were
really dead and left:

- **`level_of`** was a one-line alias for the `level_reached` that replaced it. It
  was the function I had documented as **wrong** — it required a complete level —
  and leaving the old name pointed at the new one is a trap: the name suggests "the
  level you are on" and someone would call it;
- **`missing_tools`** and **`consecutive_struggle`** were helpers the code that
  should use them does by hand or otherwise.

And two held real knowledge, so they gained tests instead of leaving. **`compile_cpp`
had never worked:**

    cc1plus: error: command-line option '-std=gnu17' is valid for C/ObjC
             but not for C++ [-Werror]

It delegated to `compile_c`, which always starts with the `CFLAGS`. The comment
said "the CXXFLAGS already carry a `-std`; the last one wins" — and there is no
last one, because `-std=gnu17` is **rejected before** the other counts. It was dead
and wrong code at the same time, which is what happens to code nobody runs. The 42
CPP modules require `-std=c++98`, and that is knowledge worth keeping — now kept and
proven to compile and run.

**`relinks`** stays, with its logic extracted: the pipeline had its own copy of the
two make strings (`Nothing to be done`, `is up to date`), and two copies of
something like that mean fixing one and forgetting the other. There is now a
`says_nothing_to_do`, and a `relinks_from` for whoever has already run `make` and
should not pay for a third compilation.

### And the tool itself introduced a false FAIL

The worst kind of bug, in this project. The memory phase compiles
`ft_strlen.asan.o` inside `.ft42-asan/`, and `check_clean` counted it: it told the
student their `make clean` **had not deleted everything**, when what remained was
ours. With the phase on, every project started being accused of this.

Caught by a test that already existed —
`test_um_projeto_que_compila_passa_a_fase_de_build` — written precisely to pin
this. Folders starting with `.ft42-` stopped counting as the student's code, in
every phase that looks for files.

### And a phase that bursts has to fail loud

Extracting `says_nothing_to_do` left an orphaned variable, and the `NameError`
**degraded the build phase silently**: the pipeline catches exceptions and reports
them as an environment warning — which is right for whoever uses the tool, because
a bug of mine should not count against the student, but it hides it from me.

It was only caught because another test looked for a finding that stopped
appearing. There is now an explicit invariant: **no phase reports "did not run"**,
neither in the fixture nor in the three real projects of the repository.

### The report knew the line and did not say it

The findings have `file` and `line`, and the `Finding.location` that formats them
**was never called**. The report said `Norm: libft.h` when it had `libft.h:63` in
hand. Knowing the line is the difference between fixing and searching.

### And the messages had to serve the error that happened

The first version used the leak text for everything. It said **"make sure there is
a `free` on every exit path"** to someone with a buffer overflow — an instruction
that solves nothing and sends them to look in the wrong place.

Each error type got its explanation, and they are the ones that actually appear
when evaluating 42 code: `heap-buffer-overflow` ("it is almost always one byte: the
missing `+ 1` of the terminator"), `heap-use-after-free` ("set the pointer to NULL
after freeing"), `double-free`, `SEGV`, `signed-integer-overflow`. Repeating the
error name explains nothing to whoever does not know it.

And the gender agrees: it said **"Este fuga vem do código de teste"** (wrong gender
in Portuguese). Text that does not read well loses the trust of whoever reads it,
which is precisely what this module exists to earn.

An honest limitation I found trying to prove this: the exercises' `main.c` came
from examshell and use generous buffers — the `ft_strcpy` one allocates 100 bytes
for short strings. **An off-by-one that falls inside that buffer is not an invalid
access and the sanitizer has nothing to point at.** Tightening the buffers would
make ft42 stricter than the exam, which is the direction of the false FAIL, so it
is not done. What the pass catches is what is really invalid: outside the allocated
block, after the `free`, and the undefined behaviour the UBSan sees.

### The doctor lied about memory

It checked `valgrind` with the caption "detect memory leaks", and the tool does not
use valgrind — it uses ASan, which **is not a binary on the PATH**: it is a
compiler capability plus `libasan`. On a system without it, `-fsanitize=address`
compiles and fails to link.

The doctor now **probes it**: it compiles a three-line program and runs it. It
costs 0.09 s and is the only honest way to answer. And the memory phase, when the
sanitizer does not work, **says it did not run** instead of passing silently — a
test that does not run has to say so, otherwise it reads as "no leaks".

### Benchmark was a binary warning

push_swap is the only Common Core project where **performance is the grade**, and
the checker only said "above the usual limit of 700" — which does not give the
grade.

It now runs **five samples per size**, with fixed seeds (a failure that does not
repeat is not fixed), and reports the **worst**, because a single sample tells of
that permutation's luck and not of the algorithm. The report gives the band's
points, the next band's target and how many operations are missing.

The repository's push_swap gets **full marks in both bands**: worst of five
samples, 637 operations at 100 numbers (limit 700) and 5302 at 500 (limit 5500).
Validated in reverse with a correct but inefficient push_swap: 3060 and 67212
operations, 0/5 in both.

---

## Freedom: the ladder guided and imprisoned

The usage test said it in two questions of yours. The first — "why do I only see
shell" — was the start screen. The second — "the person must have the option to
choose what they want to learn, FREEDOM" — was the design.

### "I only see shell"

"Next" chose **one** exercise, globally, and at level 0 it is always shell. The
Makefile track was open **from the first launch** — `make/001` only requires
knowing what a terminal is — and nothing on the screen said so.

The start now shows the other tracks already within reach, with each one's id. And
`python/001` stopped being offered at level 0: it required only the terminal, so it
appeared right after the first three shell exercises, **marked "level 4,
advanced"**. That is incoherent, and contradicts the course — Python only starts at
milestone 2. It now requires `funcao` and `string`.

### The padlock was a wall

The locked screen had **one** exit: "do what I let you". And the engine always knew
how to declare concepts — `Learner.declare` existed and was tested — but there was
no way to call it, and **nothing saved the declaration**: it was lost on exit.

I built the progression and forgot the freedom. The padlock stays, because the
information is useful — "this requires things you have not seen yet" saves time
before you bang your head. What was missing was the door:

| where | key / command | does |
|---|---|---|
| a locked item | `f` | do this exercise anyway |
| a locked item | `j` | declare what is missing and unlock what depends on it |
| the command line | `ft42 declare makefile` | 3 → 79 exercises in reach |
| the command line | `ft42 declare --level 2` | 79 → 147 |
| the command line | `ft42 declare --forget --all` | undoes it |

Declarations are saved in a new progress table, pull in prerequisites (declaring
pointers implies variables, and forcing you to declare both is bureaucracy) and
**do not count as earned** in the numbers — the text says so out loud, because a
tool that seems to let you cheat loses the trust of whoever uses it.

**The library was already free**, and that was right: the 138 pages open from the
first launch, in any of the three languages.

### And a rendering bug this revealed

The message "to undo: `ft42 declare --forget <concept>`, or `--forget --all`"
showed the backticks of the second pair. The emphasis is rendered **after**
reflowing — the ANSI codes count zero columns and would fool the measurement — so a
`` `code with spaces` `` cut by the wrap stopped matching.

The spaces inside a pair of backticks became spaces `textwrap` does not cut. It
holds for the 138 pages and for all the tool's messages.

---

## The start belonged to shell; it became the choices

> "the start page does not have to be shell's but the options of what the person
> wants to do"

The start screen opened with **one** exercise, under the label "next". That
exercise is the first unlocked one at the lowest level, and the lowest level is
shell — so the tool presented itself as a shell course. The earlier fix added a
"you can also start" block beneath it, and that treated the symptom: the start
still decided, with the choices in small print.

The start is now the question, and the whole list:

| no | option | what it is |
|---|---|---|
| 1–4 | the four tracks | shell, Makefile, exams, Python — with the counts |
| 5 | timed exam | pick the rank and the clock starts |
| 6 | library | read about a concept, always free |
| 7 | projects | evaluate what you are going to submit |
| 8 | progress | what you have done, and where you stumble |

`enter` still goes to the next exercise, as **one** of the options, for whoever
does not want to choose anything. The menu does not reorganize with progress — only
the counts change — because a menu that changes shape forces you to relearn
navigation at every step, and navigation is priority number one.

The lines derive from `TRACK_SPECS` and the installed content, and the tests ask
the menu what each option's number is instead of writing it by hand: when the
fourth track came in, a number fixed in a test started opening something else.

### Two screens that only existed for whoever already knew they existed

The **timed exam mode** was ready since 0.6.0 and only reachable through the
`ft42 exam` command. It now has a menu option, which lists the ranks with how many
exercises each has and how many are in reach. And, unlike the command — which
refused a fully-locked rank — it warns and lets you through: the padlock is a
warning, not a wall, and each exercise's `f` does the rest.

The **projects** screen returned `None` instead of a navigation step, and the loop
does `step.message` right after: typing a number there burst the tool with an
`AttributeError`. A test now sweeps every screen and requires a `nav.Step` from
each.

### And the library's language could only be changed from outside

The library index **wrote** the active language at the top and had no key to change
it: the only way was to leave and run `ft42 language fr`. Now `l` rotates among the
three, rebuilds the search index (which is built per language) and saves the
choice, like the command.

### And the confirmation message did not wrap

The line confirming what happened ("That number is not in the list", "Everything
locked in this rank") was written with `raw`, which does not wrap: a long message
overflowed on a narrow terminal and misaligned everything after it. It became
reflowed and with the emphasis rendered, like the rest.

---

## Nothing is locked, and the first question is the language

> "when I go in to do anything else I cannot, nothing has to be blocked to begin
> with"
>
> "the first one has to be the language choice"

### The door that was left standing

The previous version removed the wall from the locked screen and left it an exit
(`f`, do it anyway). It was still wrong: **a screen in front of the exercise is a
door.** Whoever picked `make/030` from the list, or ran `ft42 shell make/030`, did
not go to the exercise — they went to a screen explaining why they should not go.

Now there is no screen in front at all. The `Locked` class disappeared, and with it
the `f` key: there is no need to ask permission. The warning moved place, not
content — it went inside the exercise, next to the statement:

```
  ↑ warning  this usually comes after: asking the system for help, paths,
             navigating between folders, and 7 more. b opens the concept page, j
             says you already know — and nobody stops you from doing it now.
```

What changed by knock-on:

| before | now |
|---|---|
| a lock icon in the listings | `↑` — "comes above where you are", with a caption on the track |
| the list pushed the locked screen | enters the exercise, always |
| `ft42 shell make/030` opened the wall | opens the exercise |
| `ft42 exam --rank 02` refused with code 1 | warns and starts |
| `next_exercise` gave `None` with nothing unlocked | falls back to the first unsolved |

The last line was a small lie with a big effect: the menu offered the Exams track
with `0/70`, and `enter` answered "you have already solved everything unlocked
here". A menu that offers a path has to open it.

`j` survived, with another job: it no longer unlocks anything — nothing is locked —
but removes the warning, adjusts the ladder and changes what `enter` suggests next.
It still does not count as earned.

### The language is the first question

The library is in three languages and the choice lived in a command
(`ft42 language fr`) that newcomers do not know — and, since the previous version,
also in a key inside the library, which they also do not know. Whoever opened the
tool read everything in the language someone decided for them.

The first screen became the choice, with the label in all three languages, because
whoever needs this screen is precisely whoever may not read the first one. Once
only: after choosing, the screen is **replaced** by the menu (`nav.replace`, new)
instead of staying beneath it — otherwise `i` (home) went back to the language
choice forever.

And it tells the truth about what exists: the library is in three languages, the
exercise statements are in Portuguese.

### And a rendering bug, again at the wrap

The `make/030` statement showed the bold's asterisks. The emphasis is rendered
**after** reflowing (the ANSI codes count zero columns and would fool the
measurement) and is rendered line by line: a `**like this**` split by the wrap
ended up with the opening on one line and the closing on the other, and neither
matched.

The wrap now closes and reopens the pair it cuts. Only when the paragraph has the
delimiter in an **even** number, so a loose asterisk in a sentence ("2 * 3") does
not open a pair that never existed; and never in code lines, where `char **argv` is
no emphasis at all.

---

## Getting it right goes to the next one

> "and doing the exercises, when it is correct the program automatically goes to
> the next exercise"

A correct answer showed `✔ correct` and stayed there. To continue you needed `v` to
go back to the list and pick the next number — twenty exercises in a row were twenty
detours down the same path.

Now the correct answer **replaces** the screen with the next exercise, with the
confirmation and the explanation on top:

```
 › ✔ correct — Where am I? solved, 2/2 cases. pwd means print working directory.

 Next: 002 What is in here?.
```

Four decisions inside this:

**The explanation comes in the message**, and is not an extra. Until now, the text
that teaches the concept only appeared to whoever failed three times: whoever got
it right first never read it. It is the part of this work that teaches the most, and
it was hidden behind the error.

**It is a `replace`, not a `push`.** Solving thirty exercises in a row should not
leave thirty screens on the stack — and `v` has to go back to the list, not to the
exercise just solved.

**The next one stays on the same track**, and in exams on the same **rank**: a timed
rank-02 session cannot throw the person into 05 partway.

**The advance searches forward and then wraps around.** Whoever skips 003 and solves
004 should not be sent back on every correct answer; but neither should they be left
without 003 when the track reaches the end.

And the time only appears when it says something: "solved in 0s" is noise, and
whoever spent three minutes on an exercise wants to know.

---

## What to do now

**One thing, and only one:** tell me which the Python projects from milestone 2 are.

Everything else is done. The Python engine is built and tested — the oracle, the
ten-exercise track, the nine library pages — because none of that depended on the
answer. What depends is **each project's contract**: the list of mandatory files,
the forbidden imports, the command that runs the tests. That part cannot be written
without knowing which the projects are, the same way the libft contract could not be
written without knowing which functions the subject asks for.

When you say the names, each contract is a `subject.toml` like the other five.

### What got done

| Phase | Status |
|---|---|
| 1 Navigation | done |
| 2 Makefile, 50 exercises | done |
| 3 Library, 138 pages in pt/en/fr | done |
| 4 Exams, 70 exercises and timed mode | done |
| 5 Five project contracts | done |
| 6 Python | partly: engine done; the project names are missing |
| 7 Finishing | done |

180 exercises in four tracks (592 cases), 87 concepts on the ladder, 138 library
pages in three languages, 5 project contracts, and 508 test functions —
783 cases counting the parametrized ones.
