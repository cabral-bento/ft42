# The make text functions

## what it is

make has no loops and no lists: it has **text separated by spaces** and
functions that transform it. They are how a Makefile discovers its sources,
derives its objects and stops having one line per file.

## how you write it

    $(subst velho,novo,texto)          troca em todo o texto
    $(patsubst %.c,%.o,$(SRCS))        troca por padrão
    $(SRCS:.c=.o)                      a forma curta do patsubst

    $(addprefix obj/,$(FILES))         põe à frente de cada palavra
    $(addsuffix .o,$(NAMES))           põe atrás de cada palavra
    $(notdir src/main.c)               main.c
    $(dir src/main.c)                  src/
    $(basename src/main.c)             src/main      (tira a extensão)
    $(suffix src/main.c)               .c

    $(wildcard src/*.c)                o que existe em disco
    $(filter %.c,$(FILES))             fica com o que casa
    $(filter-out main.c,$(SRCS))       tira o que casa
    $(sort $(LISTA))                   ordena E remove repetidos
    $(words $(SRCS))                   quantas palavras
    $(word 2,$(SRCS))                  a segunda (conta de 1)
    $(firstword $(SRCS))               a primeira

    $(foreach d,$(DIRS),$(wildcard $(d)/*.c))   um ciclo, em texto
    $(shell find . -name '*.c')        a saída de um comando
    $(if $(DEBUG),-g,-O2)              escolha
    $(strip $(X))                      tira espaços a mais

    $(info mensagem)                   escreve ao ler o Makefile
    $(warning aviso)                   idem, com ficheiro e linha
    $(error falta o ficheiro)          interrompe com erro

## how it works

**Everything is a list of space-separated words.** There are no commas, no
quotes, and an extra space is an extra empty word. That is why `$(SRCS) ` with a
trailing space still works, but `$(addprefix obj/, $(FILES))` — with a space
after the comma — puts the space **inside** the prefix.

**Arguments are separated by commas, and the space after the comma counts.** It
is the number-one mistake with make functions: `$(subst a, b, texto)` replaces
`a` with ` b` and looks inside ` texto`.

**`%` is the wildcard of the pattern functions.** In `patsubst` it matches
anything and reappears on the other side: `$(patsubst %.c,%.o,main.c util.c)`
gives `main.o util.o`.

**The short form `$(SRCS:.c=.o)` is a disguised `patsubst`** and only replaces
the **end** of each word. For any other transformation, it is the full
`patsubst`.

**`wildcard` looks at the disk; `patsubst` does not.** `$(wildcard src/*.c)`
gives the files that exist **at the moment make reads the Makefile** — a file
created by the build itself does not appear.

**`sort` also removes duplicates.** It is the shortest way to deduplicate a
list, with the side effect of sorting it — which sometimes matters and sometimes
does not.

**`shell` runs a command while **reading** the Makefile**, not while running the
rule. Inside a recipe, the command is run by the shell as usual and you do not
use `$(shell ...)`.

**There are two kinds of assignment and the difference matters.** `=` is
recursive: the value is re-evaluated every time it is used. `:=` is simple: it
evaluates once, on the line where it is. With `$(shell ...)` or
`$(wildcard ...)` on the right-hand side, `=` runs the command **every** time.

**`$$` is a literal `$` for the shell.** In a recipe, `$(VAR)` is make's and
`$$VAR` is the shell's. Forgetting one of the two dollars causes half of all
"it works on the command line and not in the Makefile".

## examples

The pair that appears in every 42 Makefile:

    SRCS = main.c util.c parse.c
    OBJS = $(SRCS:.c=.o)

Objects in one subdirectory, from sources in another:

    SRCS = src/main.c src/util.c
    OBJS = $(patsubst src/%.c,obj/%.o,$(SRCS))

The same with the path functions, when sources live in several directories:

    OBJS = $(addprefix obj/,$(notdir $(SRCS:.c=.o)))

Discovering the sources without writing them by hand:

    SRCS = $(wildcard src/*.c)
    SRCS = $(shell find src -name '*.c')     # desce pelas subpastas

Sources in several directories, with a loop:

    DIRS = src src/parse src/exec
    SRCS = $(foreach d,$(DIRS),$(wildcard $(d)/*.c))

Dropping `main.c` to build a test library:

    LIB_SRCS = $(filter-out src/main.c,$(SRCS))

A useful message, and an error that stops:

    $(info a compilar $(words $(SRCS)) ficheiros)

    ifndef NAME
        $(error o NAME não está definido)
    endif

Flags that change with a variable from outside:

    CFLAGS = -Wall -Wextra -Werror $(if $(DEBUG),-g -fsanitize=address,-O2)

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `$(addprefix obj/, $(F))` | the prefix becomes `obj/ ` with a space | no space after the comma |
| `$(SRCS:.c=.o)` to change directory | it only swaps the suffix | `$(patsubst src/%.c,obj/%.o,...)` |
| `SRCS = $(shell find ...)` with `=` | runs the `find` on every use | `:=` |
| `$(wildcard obj/*.o)` for the objects | lists what **already** exists | derive it from the sources |
| `$$(VAR)` in a recipe | the shell does not know make's variable | `$(VAR)` |
| `$(VAR)` for a shell variable | make expands it to nothing | `$$VAR` |
| `$(error ...)` inside a recipe | make stops while **reading**, not running | `exit 1` in the recipe |
| one line per file | 40 identical rules | pattern rule + `patsubst` |

## see also

- **Makefile variables** — `=`, `:=`, `?=`, `+=` and where values come from
- **pattern rules** — the `%` on the rules side
- **automatic variables** — `$@`, `$<`, `$^`
- **conditionals in the Makefile** — `ifeq`, `ifdef` and the flags that change
- **the complete Makefile** — where all of this comes together
