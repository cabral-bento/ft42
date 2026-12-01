# make for real: order, parallelism and special rules

## what it is

The parts of make that solve the problems that appear when a project grows:
object directories, parallel builds, half-written targets, and rules that make
invents on its own.

## how you write it

    $(OBJS): | obj               pré-requisito só de ORDEM
    obj:
    →   mkdir -p obj

    $(OBJS): obj/%.o: src/%.c    regra de padrão ESTÁTICA
    →   $(CC) -c $< -o $@

    .DELETE_ON_ERROR:            apaga o alvo se a receita falhar
    .ONESHELL:                   a receita toda numa shell só
    .NOTPARALLEL:                desliga o -j neste Makefile
    .SECONDARY: $(INTERMEDIOS)   não apagar os ficheiros intermédios
    .SUFFIXES:                   (vazio) desliga as regras de sufixo antigas

    MAKEFLAGS += --no-builtin-rules --no-print-directory
    make -j4                     quatro receitas ao mesmo tempo
    make -n                       mostra o que faria, sem fazer
    make -B                       refaz tudo, ignorando as datas
    make -q alvo                  responde pelo código: está actualizado?

    $*      o que o % casou        $(@D)   a pasta do alvo
    $?      as dependências mais recentes que o alvo
    $(@F)   o nome do alvo sem a pasta

## how it works

**make compares timestamps, and a directory's timestamp changes every time a
file is created inside it.** That is why `$(OBJS): obj` is wrong: each new
object changes the directory's time, and a directory newer than an object makes
make rebuild that object. `|` fixes it: `$(OBJS): | obj` says "the directory
must exist, but do not look at its time".

**A pattern rule (`%.o: %.c`) applies to any target that fits; a static one
(`$(OBJS): obj/%.o: src/%.c`) applies only to the list.** The static one is
safer in projects with several directories: it stops make from trying to build
`any/thing.o` with the wrong rule.

**`.DELETE_ON_ERROR` is the special rule that most deserves to be used and least
is.** Without it, a recipe that fails halfway leaves the target written and
incomplete — and the next `make` sees a file newer than its prerequisites,
decides it is up to date, and uses a corrupt binary.

**Every line of a recipe is a new shell.** `.ONESHELL` changes that for the
whole Makefile, and with it `cd` and shell variables survive between lines. The
cost is that per-line error checking goes away: an error in the middle does not
stop the recipe unless you add `set -e` at the top.

**`-j` only works if **all** the dependencies are declared.** Serially, a
forgotten dependency works by accident — the file order saves you. With `-j4`,
two recipes run at once and the one that needed the other fails. A Makefile that
only works without `-j` is a Makefile with a bug.

**make has implicit rules and they get in the way.** In a project with `main.c`
and no Makefile, `make main` compiles. It is handy and, in a real project, a
source of surprises: a target whose name resembles an implicit rule gets built
unexpectedly. `MAKEFLAGS += --no-builtin-rules` turns them off.

**The automatic variables nobody uses and should:** `$*` is what the `%` matched
(the *stem*), `$(@D)` is the target's directory — `mkdir -p $(@D)` creates the
object's directory at any depth — and `$?` is only the prerequisites newer than
the target, which is what an archive target wants.

**`make -n` is the debugging tool.** It shows the commands it would run, without
running them. With `$(MAKE)` in recursive recipes the `-n` propagates; with a
hand-written `make`, the sub-make runs for real and ruins the dry run.

## examples

The object directory, done right:

    OBJDIR = obj
    OBJS = $(addprefix $(OBJDIR)/,$(SRCS:.c=.o))

    $(OBJS): | $(OBJDIR)

    $(OBJDIR):
    →   mkdir -p $(OBJDIR)

Or, with no rule for the directory, using the automatic variable:

    obj/%.o: src/%.c
    →   mkdir -p $(@D)
    →   $(CC) $(CFLAGS) -c $< -o $@

A static rule, which only serves the list we know about:

    $(OBJS): obj/%.o: src/%.c
    →   $(CC) $(CFLAGS) -c $< -o $@

Protecting yourself from a corrupt target:

    .DELETE_ON_ERROR:

One line, at the top, and never again a half-written binary.

Linking while excluding the headers from the prerequisites:

    $(NAME): $(OBJS) $(HEADERS)
    →   $(CC) $(CFLAGS) $(filter %.o,$^) -o $@

Without the `filter`, `$^` would hand the `.h` files to the linker.

Building in parallel, and making sure it is safe:

    make -j4
    make -j4 2>&1 | tee registo    # se falhar com -j e não sem, há deps a faltar

Seeing what make would do:

    make -n
    make -n re        # mostra o fclean e o all, sem apagar nada

Generating rules with `eval`, for three identical libraries:

    define REGRA
    $(1)/$(1).a:
    →   $(MAKE) -C $(1)
    endef

    $(foreach l,$(LIBS),$(eval $(call REGRA,$(l))))

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `$(OBJS): obj` | rebuilds everything on each new object | `$(OBJS): \| obj` |
| no `.DELETE_ON_ERROR` | a corrupt target looks up to date | add the line |
| `cd x` on one line and the rest on another | each line is a new shell | join with `&&`, or `.ONESHELL` |
| `make -j` on a Makefile with missing deps | fails at random | declare the dependencies |
| `$^` in a link with headers | passes the `.h` to the linker | `$(filter %.o,$^)` |
| `make` instead of `$(MAKE)` | `-n` and `-j` do not propagate | `$(MAKE)` |
| targets with no `.PHONY` next to a file of the same name | make thinks it is done | `.PHONY: all clean fclean re` |
| trusting the implicit rules | builds in unexpected ways | `--no-builtin-rules` |

## see also

- **the make text functions** — how the lists are built
- **conditionals and inclusion** — `-MMD -MP` and the configuration
- **pattern rules** — the `%` and the automatic variables
- **the complete Makefile** — all of this together, in a project
- **robust scripts** — the same fail-early idea, in the shell
