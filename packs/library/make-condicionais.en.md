# Conditionals and inclusion in the Makefile

## what it is

A Makefile that changes behaviour: debug flags, operating system, variables
coming from outside, and pieces of Makefile kept in another file.

## how you write it

    ifeq ($(CC),cc)
        ...
    else ifeq ($(CC),clang)
        ...
    else
        ...
    endif

    ifneq ($(DEBUG),)      se NÃO for vazio
    ifdef DEBUG            se estiver definida (mesmo vazia)
    ifndef NAME            se não estiver definida

    include config.mk      lê outro ficheiro; FALHA se não existir
    -include deps.d        lê se existir; ignora se não
    include $(OBJS:.o=.d)  todos os ficheiros de dependências

    make DEBUG=1           variável da linha de comandos (ganha a tudo)
    DEBUG=1 make           variável de ambiente
    export CFLAGS          passa para os sub-make e para as receitas
    $(MAKE) -C dir         chama o make noutra pasta

    alvo: CFLAGS += -g     variável só para este alvo

## how it works

**Conditionals belong to make and live in the margin.** `ifeq` and `endif` take
no TAB: a line with a TAB is a recipe. And they are evaluated when the Makefile
is **read**, not when the rule runs — so they cannot depend on anything that
happens during the build.

**`ifeq ($(A),$(B))` compares text.** No quotes, no extra spaces: a space after
the comma enters the comparison. With variables that may carry extra spaces, it
is `ifeq ($(strip $(A)),$(strip $(B)))`.

**"Empty" is the only notion of false.** `ifeq ($(DEBUG),)` is "DEBUG is
empty", and `ifneq ($(DEBUG),)` is "it has something". There is no `0` and no
`false`: `DEBUG=0` is true.

**`ifdef` is not `ifneq`.** `ifdef` asks whether the variable **exists**, even
empty; `ifneq ($(X),)` asks whether it has content. `X=` defined but empty
passes `ifdef` and fails `ifneq`.

**A variable's value has four possible origins, with a priority order.** From
strongest to weakest: `make VAR=value` on the command line, the assignment in
the Makefile, the environment variable, and make's built-in default. That is
why `make CFLAGS=-O0` beats the `CFLAGS` written in the file — and why `?=`
exists, to give a value only when nobody else gave one.

**`include` fails if the file is missing; `-include` does not.** That is the
whole difference for automatic dependencies: on the first build the `.d` files
do not exist yet, and an `include` would stop make.

**What `include` brings is text, in the place where it sits.** Variables, rules,
conditionals — anything a Makefile can hold. That is how you split a big
Makefile into pieces, and how you share configuration between projects.

**`export` passes the variable to sub-makes and to recipes.** Without it, a
variable from the parent Makefile does not reach `$(MAKE) -C lib`. With
`export` it arrives as an environment variable — but still loses to an
assignment in the child Makefile.

**Target-specific variables (`target: CFLAGS += -g`) apply to the rule and to
all its prerequisites.** It is the clean way to have a `debug` target without
duplicating recipes.

## examples

A debug mode without duplicating anything:

    CFLAGS = -Wall -Wextra -Werror

    ifdef DEBUG
        CFLAGS += -g3 -fsanitize=address
        LDFLAGS += -fsanitize=address
    endif

And you use it with `make DEBUG=1`.

A debug target, with a target-specific variable:

    debug: CFLAGS += -g3 -fsanitize=address
    debug: re

Detecting the system, which is what makes a Makefile work on Mac and Linux:

    UNAME := $(shell uname)

    ifeq ($(UNAME),Darwin)
        MLX = -framework OpenGL -framework AppKit
    else
        MLX = -lXext -lX11 -lm
    endif

Demanding a variable, with a useful message:

    ifndef DESTINO
        $(error define o DESTINO: make instalar DESTINO=/opt)
    endif

Configuration in a separate file:

    # config.mk
    CC = clang
    CFLAGS = -Wall -Wextra -Werror -O2

    # Makefile
    include config.mk

Automatic dependencies — the full pattern:

    CFLAGS += -MMD -MP
    OBJS = $(SRCS:.c=.o)

    -include $(OBJS:.o=.d)

`-MMD` makes the compiler write one `.d` per object listing the headers it
depends on; `-include` reads them; `-MP` avoids an error when a header is
deleted. Three lines, and never again a `make` that fails to rebuild what it
should.

Calling make in another directory:

    $(LIBFT):
    →   $(MAKE) -C libft

`$(MAKE)` and not `make`: it preserves the options (`-j`, `-n`) and avoids
warnings.

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `ifeq` with a TAB in front | it is read as a recipe | in the margin, no TAB |
| `ifeq ($(A), $(B))` | the space enters the comparison | no space after the comma |
| `ifeq ($(DEBUG),0)` expecting false | `0` is text, and it is true | `ifeq ($(DEBUG),)` |
| `ifdef` to test content | `X=` empty passes | `ifneq ($(X),)` |
| `include deps.d` on the first build | make stops: the file is missing | `-include` |
| `make` instead of `$(MAKE)` | loses `-j`, warns | `$(MAKE) -C dir` |
| a variable with no `export` in a sub-make | the child does not see it | `export VAR` |
| `CFLAGS = -O2` expecting to beat `make CFLAGS=-O0` | the command line wins | `?=`, or `override` |

## see also

- **the make text functions** — `$(if ...)` for a single expression
- **Makefile variables** — `=`, `:=`, `?=`, `+=` and the origin priority
- **the recursive Makefile** — `$(MAKE) -C` and what it costs
- **automatic dependencies** — `-MMD -MP` explained line by line
- **robust scripts** — the same problem (configuration and environment) in the shell
