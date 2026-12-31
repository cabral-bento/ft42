# Content plan: 200 exercises per track, and the library as a man page

> "we're going to need 200 exercises for all of Python, covering everything but
> in a way that is progressive in terms of difficulty"
>
> "the same has to hold for all the others, shell, makefile and c, with the
> concepts in the library well explained like a man page, only simplified and
> better"

This is the working document for the expansion. It lives here, not in anyone's
head, because it is the work of many sessions: what is done is marked, and what
is left is in the order it gets done.

## The real size

| track | now | target | left |
|---|---|---|---|
| shell | **213** | 200 | **0** |
| make | **212** | 200 | **0** |
| exams (205 in C, 18 in Python) | **223** | 200 | **0** |
| python | **216** | 200 | **0** |
| **exercises** | **864** | **800** | **0** |
| concepts on the ladder | 107 | ~120 | ~13 |
| library pages (76 per language) | 228 | ~360 | ~132 |

None of these numbers is negotiable downwards, but none is met in one push
either: each batch has to pass the suite, and the suite runs **each exercise's
reference solution against its own oracle**. Bad content does not reach the end
of the batch.

## The rule that makes this possible

A new exercise costs little. A new **concept** costs three library pages (pt, en,
fr), because two tests hold each other up:

- `test_paginas_cobrem_tudo_o_que_e_puxado` — every concept an exercise requires
  or teaches must have a page (nine of ranks 02 to 06 still do not, and are named in
  `SEM_PAGINA_AINDA`, a list that can only shrink);
- `test_nao_ha_paginas_que_ninguem_puxa` — no page exists without an exercise
  that pulls it.

The place of an exercise is a line in `src/ft42/packs/ordem/<track>.toml`, and not its
id. A track is cut in up to twelve themes (`[[tema]]`, with its name in the three
languages), and the line goes in one of them: in `base` if it is what a learner starts
that theme with, in `fundo` if it goes deeper. The order of study is every `base`, and
then every `fundo`; nothing may ask for a concept that only comes later. Only the exams
from rank 02 on have no theme, and their line is in `ordem`. An id never changes and is never used again, because progress is stored by it. An
exercise that leaves goes to `arquivados` in the same file: it is still loaded, and
whoever solved it keeps it. The tracks themselves are the table in
`src/ft42/core/trilhos.py`.

What an exercise teaches (`teaches`) can be corrected in its file, but ft42 works out what
a learner knows from the solved exercises and from today's labels: taking a concept away
from an exercise would take it from whoever solved it. `src/ft42/packs/etiquetas.toml`
keeps what it taught before, in `dava`, and `tests/test_etiquetas.py` says which line is
missing. The 55 of rank 02 have their labels there too, in `ensina`, because their file
stays as it was imported.

A new page goes in one of the 11 subjects of `src/ft42/packs/ordem/biblioteca.toml`, 10
pages at most in each. The `grupo` of a theme is the number of its subject there.

Hence the choice of **broad concepts**: 12 for all of Python instead of 26. Fewer
pages, each with more substance — which is exactly what a well-made man page is.

## The page format: a simplified man page, and better

A man page is the best form ever invented for answering "what is this and how do
I use it" — and the worst for teaching. What we keep is the **structure**: always
knowing where the answer is. What we fix is the rest: the man page assumes you
already know.

Each page now has, in this order:

```markdown
# <readable title>

## what it is
One sentence. The definition you keep in your head.

## how you write it
    the form, or the forms, in a code block

## how it works
The real explanation — the body these pages already have.

## examples
From the simplest to the one really used, with the output in view.

## common mistakes
| what you write | what happens | what you meant |

## see also
The neighbouring concepts, by the names the ladder gives them.
```

The three languages have the **section titles translated** (there is already a
test for that) and the code blocks **identical** (there is one for that too).

## Order of work

1. **The format and the tests that enforce it** — the test requiring the man
   sections on every page, in all three languages. Without it, the format is an
   intention.
2. **Python 10 → 200**, in batches of ~20, each batch with the concepts it
   introduces and the pages for those concepts.
3. **Shell 50 → 200**, likewise.
4. **Makefile 50 → 200**, likewise.
5. **C/exams 70 → 200**, likewise.
6. **Retrofit the man format** onto the 138 pages that already exist.

Step 6 comes last on purpose: the pages that exist already teach well, and what
they lack is the structure. The ones born now are born with it.

## The Python map (200)

Twelve broad concepts, and the exercises per concept. The progression is the
order of the ids: `python/001` is `print("hello")` and `python/200` is an async
server.

| ids | concept | what enters |
|---|---|---|
| 001–010 | `python-base` *(done)* | print, input, argv, lists, dictionaries, files, functions, tests |
| 011–030 | `python-tipos` | int/float/str/bool/None, conversions, `//` and `/`, modulo, `is` vs `==`, truthiness, `chr`/`ord`, float imprecision |
| 031–060 | `python-colecoes` | indices and slices, list methods, tuples and unpacking, dictionaries, sets, aliasing and copies, mutability |
| 061–090 | `python-controlo` | if/elif, while, for, `range`, `enumerate`, `zip`, break/continue/else, nested loops, matrices, `any`/`all` |
| 091–115 | `python-strings` | f-strings, `format`, methods, `split`/`join`, text slices, `bytes` vs `str`, immutability |
| 116–135 | `python-compreensoes` | list/dict/set comprehensions, generator expressions, `map`/`filter`, `lambda`, `sorted(key=)` |
| 136–150 | `python-funcoes` | default arguments and the mutable trap, `*args`/`**kwargs`, scope, closures, decorators, type annotations |
| 151–165 | `python-ficheiros` | `open`/`with`, modes, lines, `pathlib`, `csv`, `json`, encodings |
| 166–178 | `python-excecoes` | try/except/else/finally, `raise`, custom exceptions, EAFP vs LBYL, `assert` |
| 179–192 | `python-classes` | `__init__`, methods, `__str__`/`__repr__`/`__eq__`/`__len__`, properties, inheritance, `dataclass` |
| 193–197 | `python-modulos` | `import`, `__name__`, packages, `re`, `collections`, `itertools` |
| 198–200 | `python-concorrencia` | `threading`, `asyncio`, sockets |

The two concepts that already exist — `python-ambiente` and `python-testes` —
stay where they are: the environment and the tests cut across everything, and
each new batch adds exercises to them instead of giving them a block of their
own.

### A Python exercise that asks for a function

Give it a `signature` and cases with `call`. ft42 makes each call with the
reference and with the answer and compares what they **return**; a forgotten
`print` only warns. Every `python/` exercise that names a function or class to
write is done.

```toml
signature = "def nota(valor: int) -> int:"   # as in the statement

[[exercise.case]]
call = "nota(15)"

[[exercise.case]]
call = "nota(50)"
raises = "ValueError"     # this exception, or a child of it
message = true            # its text counts too: the statement gives it

[[exercise.case]]
setup = "v = [3, 1]\nordenada(v)"   # lines before the call
call = "v"                          # did it change its argument?
files = { "notas.txt" = "12\n" }    # only this case; `given` is for all
```

- **Signature.** One `def` or `class` per line, methods indented. The types it
  promises are required (`-> int` refuses `3.0`, `-> list[int]` refuses a
  tuple); without them, either passes. The whole table, with NaN, sets and
  generators, is at the top of `core/chamada.py`.
- **At least two cases per function that a fixed answer, or a table of the values
  in sight, does not get.** A student sees the value of each case that fails.
  `each` makes many calls of one case, in one run, and no table fits it:

  ```toml
  [[exercise.case]]
  call = "dividir(a, b)"
  each = "a in range(30) for b in (1, 4, 7)"   # what goes after a `for`
  ```

  The first call that differs is shown with its values, `dividir(0, 4) returned
  ...`. `setup` runs again for each one and may use the names too. Do not sweep
  with a list, `[f(n) for n in range(30)]`: the student would have to find which
  one failed. For a class, one case with two objects alive.
- **State.** The loose code of the answer has already run: a function that
  remembers (`mal(item, lista=[])`) is compared from one call to the next, never
  from the start.
- **What a constructor receives** has to be in the statement, `Aluno(nome, nota)`:
  a class that takes the whole line is right until a `call` builds one.
- **What comes back** is a number, text, `None`, list, tuple, set, dictionary or
  iterator. For an object of a class, call what shows it: `str(c)`, `p.x`,
  `Ponto(1, 2) == Ponto(1, 2)`.
- **A function that exists to write on the screen** has `prints = true`.
- **When the order does not matter**, say so and call `sorted(f(x))`.
- **Changing an old exercise.** Put the `call` cases before the ones there are,
  which go on checking the program. Drop `name = "sem entrada"` there, and
  `cases` in the translation. Every `call` has to follow from the statement: if
  it does not, add the sentence in both languages and run
  `python3 tools/carimba_traducoes.py`.
- **Portuguese spelling.** `python3 tools/ortografia.py` says which words still
  have the old spelling or no accent, and `--escreve` changes them. The words are
  in `tools/ortografia.tsv`. It leaves code, terminal examples and the imported
  exams alone, and does not tell `e` from `é`: read the sentence.
- **Proof.** Add two right answers (one unusual) and the wrong ones, among them
  one that only knows the examples, to `tests/test_py_funcoes_pedidas.py`.

From `python/136` on, the first lesson on functions, every solution annotates its
parameters and what it returns; before it, none does. A test checks the first
part. `Callable` and `Iterator` come from `typing`, which is always allowed;
so are `collections.abc` and, in `python/`, `sys`. Any other module that a right
answer would use goes in `allowed_imports`.

An exercise that reads a given file has a second case with other `files`, or the
output copied from the first one passes.

### An exercise of a Python exam (ranks 03 to 05)

They go in `src/ft42/packs/exames-py/rank03.toml` (one file per rank), in the
same format, with a `signature` and `call` cases. ft42 refuses to load one that
breaks these:

- `id = "exame-py/031-nome"`: rank 03, level 1. Any number of exercises can
  share a level, and an id never changes.
- `filename = "nome.py"`, the name in the id. The answer goes in
  `<folder>/nome/nome.py`; `title` is the same name.
- `signature` is never empty.

And, because of the exam: `allowed_imports = []`, and a statement that says
there are none; `level` is the rung on the ladder of concepts, not the level of
the exam; `hints` and `explanation` are for the training only. Each one needs a
line in `packs/ordem/exame.toml`, after the C ones, and its English in
`packs/i18n/en/`.

Rank 03 is open, with 18 exercises: three per level, of similar difficulty, that
train different things. No two of the 18 share an idea. Their proof is
`tests/test_exame_py_rank03.py`: two right answers and the wrong ones for each,
with one wrong answer for each rule of the statement.

**A rank opens by itself** when each level has at least `minimo` exercises
(3). Levels, time and that number are in the table of `core/ranks.py`. Until
then its exercises are in no list and no total, but `ft42 doctor --ci`
grades them. To see the exam before that, point the test launcher
(`tests/ft42_com_exame.py`) at another folder.

Taking one out, or closing a rank, never ends an exam somebody is taking: the
level gives another of its exercises. With none left, it ends and says why.

## The shell map (200)

| ids | what enters |
|---|---|
| 001–030 | the terminal: `pwd`, `ls`, `cd`, create, copy, move, delete, view, `man`, globbing, names with spaces |
| 031–070 | redirection and pipes: `>`, `>>`, `<`, `2>`, `/dev/null`, `tee`, `grep`, `sort`, `uniq`, `cut`, `tr`, `wc`, `head`/`tail` |
| 071–120 | text and files for real: `sed`, `awk`, `find`, `xargs`, permissions, links, `tar`, `diff`, `stat`, dates |
| 121–170 | scripts: shebang, variables, quoting, `$(...)`, arithmetic, `test`, if/for/while/case, functions, `$?`, `getopts`, here-doc, arrays, parameter expansion |
| 171–200 | robustness and tools: `set -euo pipefail`, `IFS`, `find -print0 \| xargs -0`, signals, processes, `trap`, descriptors, `mktemp`, and genuinely composed scripts |

### Shell and make: who copies the output must not pass

Give a second case with other data: another `setup`, `args` for the answer to read in
`$1`, or in make one more step, with another value (`make mostrar SRCS="a.c b.c"`). The
statement says it. `python3 tools/saida_copiada.py shell/013` says what a copy gets;
without ids it writes `tools/saida_copiada.tsv`, where a `base` exercise that a copy
passes says why, in the last column.

In shell, the exit code only counts if the reference ends with an error in one of
the cases, or if the answer complains on stderr. If it has to be one in
particular, say which in the statement and give a case that ends with it. In
a `verifica`, that goes command by command, and one that writes nothing is judged
by its code: `bash ./x.sh && echo ok` asks for a 0.

### A script judged by what it does

An exercise that asks for a script only saw that the file existed. With
`verifica`, commands run after the answer, on its side and on the reference's,
and what they write and their exit codes have to be the same:

```toml
format = "shell-2"        # the first line of the file, before any table

[[exercise.case]]
compare = ["stdout", "status", "tree"]
verifica = [
  "bash ./conta.sh x",
  "bash ./conta.sh 'um dois' tres",
]
```

- **At least two, with results a fixed output does not get**, and everything they
  look at has to follow from the statement. If it does not, add the sentence in
  both languages and run `python3 tools/carimba_traducoes.py`.
- **`bash ./x.sh`**, not `./x.sh`: that would ask for a `chmod +x`. ft42 runs
  it with what its first line says (`sh`, `zsh`, `python3`, `awk`), and without
  one, with `bash`. A program this machine does not have is «not evaluated».
- **Each command starts clean of what the script left before**, the answer's own
  run included: `rm -f onde.txt; bash ./limpa.sh; cat onde.txt`.
- A command is shell: `printf '1\n' | bash ./le.sh`, `cd sub && bash ../x.sh`.
  One line, up to 68 letters: the student sees it and copies it.
- Each one has a box of its own, so nothing the answer changed (an alias, the
  `PATH`, a process left running) reaches it. Python is `python3 -I`: without it,
  it would import files the answer left there.
- The errors are not compared. When they matter, `2>&1`.
- **What a script uses inside** is not in its output: with `rm` in the last line
  or with a `trap`, it writes the same. A `grep` is fooled by a comment, and
  refuses ways of writing it nobody thought of. `ft42-watch` runs the script and
  looks at the shell before each command: `ft42-watch -e ./x.sh` (or `-u`: is it
  ever on?), `ft42-watch exec ./x.sh` (is one run?), and `ft42-watch trap ./x.sh
  file.txt`: is it a `trap` on `EXIT` that cleans the file, or what `mktemp`
  made? Put it after the commands that run the script; with a `cena` it does not
  work.

**With processes around the answer**, `cena` prepares them in the box, and has to
wait until they are ready. Scene, answer and checks share that box; at the end
nothing in it survives.

```toml
[[exercise]]
precisa = ["ss", "python3"]   # without one: «not evaluated», never a fail

[[exercise.case]]
cena = """
setsid python3 -m http.server 8080 --bind 127.0.0.1 >/dev/null 2>&1 &
until ss -ltn | grep -q ':8080 '; do sleep 0.05; done
"""
compare = []
verifica = ["ss -ltn | grep -q ':8080 ' && echo ocupada || echo livre"]
```

- Where `bwrap` does not work, a `cena` is not evaluated either.
- `tree` and `modes` do not go with it: look at the folder in `verifica`.
- Add decoys (a second service, other ports), and run the wrong answers ten
  times: `FT42_VOLTAS=10 pytest tests/test_ensaios_linux.py`, where thirteen
  examples are.
- It is not for hiding things: an answer can read `/proc`. What keeps it from
  touching the checks needs Linux 6.12 to hold signals, and 5.13 for the rest.

**Repair this file.** `filename` makes the answer a file and not a command, and
`starter` is what it has at first. Nothing runs by itself, so every case needs
`verifica`. A Makefile exercise has `starter` and `precisa` too (`format =
"make-2"`); what runs after it are its `steps`.

```toml
filename = "notas.service"
starter = """
[Service]
ExecStart=sleep 60
"""
```

**A pack is code that is trusted.** Its `setup` runs on the machine, outside the
box, and its text goes on the screen. Read one from somebody else before using it.
Names in `precisa` and `filename` have only letters, digits and `._+-`.

`format` is there for `ft42-packs`. It copies only the fields it knows, and one
from before these would drop them without a word; asked for a format it never
heard of, it refuses, and ft42 reads the file in Python.

### In C and Python: the files a program creates, and a second `main.c`

```toml
format = "c-2"                 # C only, and the first line; without a comment

[[exercise]]
hidden_main = """..."""        # C: the cases with `hidden` run with this one

[[exercise.case]]
hidden = true
[[exercise.case]]
files = { "dados.txt" = "x" }  # over those of `given`; in Python too
without = ["dados.txt"]        # C: «if it does not open»
creates = ["copia.txt"]        # in Python too: compared with the reference's
permissions = true             # C: and with the reference's permissions
```

- **`hidden_main`** needs a `main.c` in `given`, that calls the same functions:
  a table with the outputs of the first one no longer passes. What it calls has
  to follow from the statement, and its own functions are `static`: a name the
  answer also uses would not link, and is «not evaluated».
- **`creates`** is byte for byte in C, where the statement says what is in the
  file, and `permissions` only where it says which ones. In Python one newline more or less at the end does not count. A link, a
  folder or a FIFO with that name is «did not create the file».
- A case with `files`, `without` or `creates` runs in a folder made again for
  each run, the sanitizer's included. Other files left there do not count.
- **The statement says it**: that the file is looked at, that there are other
  values. Without that, whoever fails does not know what was missing.
- `python3 tools/saida_copiada_c.py exame/017` tries an answer that only repeats
  the output the student sees. `saida_copiada_c.tsv` has a line for each exercise,
  and a test asks for a reason where the copy passes.
- A second `main.c` costs four more compilations, about a quarter of a second.
- The proofs are in `tests/dados/varios_ficheiros.toml` and `_py.toml`.

### In C: several files, `BUFFER_SIZE`, and the Norm

```toml
[[exercise]]
filename = "lista.c"           # the main one, with its `solution`, as always
hidden_helpers = true          # a visible name the reference does not have fails
norm = true                    # `norminette` counts, once the cases pass
[[exercise.asked]]             # the others, one by one, in order
name = "lista.h"
solution = """..."""           # and `starter`, if it starts with something
[[exercise.case]]
buffer_size = 42               # compiled with -D BUFFER_SIZE=42
```

- **Only what is asked for compiles**, besides `given`: the statement lists
  every file. In an exercise with `asked`, every `.c` of `given` is part of the
  program.
- **A header without a guard** is only noticed if a `main.c` includes it twice
  and it defines a `struct`: prototypes alone can be repeated.
- **`hidden_helpers`** needs a statement that asks for `static`, and one that
  leaves no reason to share a helper between two `.c`.
- **`buffer_size`** and `hidden` together give at most 4 programs. Each one is
  compiled for the reference, the answer and the memory.
- **`norm`**: a missing 42 header is only a warning. Without `norminette`, or if
  it does not finish, the answer is «not evaluated»: neither right nor wrong.

## The Makefile map (200)

| ids | what enters |
|---|---|
| 001–040 | rules, targets, prerequisites, the TAB, `@`, `.PHONY`, `clean`/`fclean`/`re`, variables `=` `:=` `?=` `+=` |
| 041–090 | automatic `$@ $< $^ $?`, pattern rules, text functions (`wildcard`, `patsubst`, `subst`, `addprefix`, `notdir`) |
| 091–140 | conditionals, `include`, `-include`, `foreach`, `call`, `shell`, order-only prerequisites, `VPATH`, libraries and `ar` |
| 141–180 | automatic dependencies `-MMD -MP`, parallelism `-j`, recursion and `-C`, relink, norm and sanitizer targets |
| 181–200 | the full Makefile of each Common Core project, with the constraints the moulinette imposes |

## The C map (200)

The 70 imported from 42_examshell stay (ranks 02 to 06). The 130 new ones cover
the C the exams assume and do not teach:

| ids | what enters |
|---|---|
| 100–139 | `write`, loops, conditions, characters, conversions, `argc`/`argv` |
| 140–179 | pointers, pointer arithmetic, arrays, strings by hand, `const` |
| 180–219 | `malloc`/`free`, matrices, dynamic strings, memory ownership |
| 220–259 | `struct`, linked lists, function pointers, recursion |
| 260–299 | bits, files, `read`/`write`, parsing, sorting, complexity |

The ids of the imported exams start at `exame/02...`; the new ones go into their
own id space so they do not collide with what examshell numbered.

## Status

- [x] Page format defined (this document)
- [x] Test enforcing the man sections (`tests/test_library.py`, `MAN`)
- [x] Python 011–030 · `python-tipos`
- [x] Python 031–060 · `python-colecoes`
- [x] Python 061–090 · `python-controlo`
- [x] Python 091–115 · `python-strings`
- [x] Python 116–135 · `python-compreensoes`
- [x] Python 136–150 · `python-funcoes`
- [x] Python 151–165 · `python-ficheiros`
- [x] Python 166–178 · `python-excecoes`
- [x] Python 179–192 · `python-classes`
- [x] Python 193–200 · `python-modulos`, `python-concorrencia`
- [x] **Python complete: 200 exercises, 471 cases, 12 concepts, 36 pages**
- [x] Shell 051–080 · `shell-filtros`
- [x] Shell 081–110 · `shell-sed-awk`
- [x] Shell 111–140 · `shell-ficheiros`
- [x] Shell 141–175 · `shell-guiao`
- [x] Shell 176–200 · `shell-robusto`
- [x] **Shell complete: 200 exercises, 5 new concepts, 15 pages**
- [x] Makefile 051–090 · `make-funcoes`
- [x] Makefile 091–120 · `make-condicionais`
- [x] Makefile 121–150 · `make-avancado`
- [x] Makefile 151–200 · `make-projeto`
- [x] **Makefile complete: 200 exercises, 4 new concepts, 12 pages**
- [ ] C 100–299
- [ ] Retrofit the man format onto the 138 old pages
