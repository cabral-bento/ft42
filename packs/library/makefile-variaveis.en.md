# Makefile: variables and substitution

## Defining and using

    NAME = program
    CC = cc
    CFLAGS = -Wall -Wextra -Werror

    $(NAME): main.c
    →   $(CC) $(CFLAGS) main.c -o $(NAME)

The definition does **not** take a tab. You read it with `$(NAME)`, and the
parentheses are required for names longer than one letter: `$NAME` is read as
`$(N)AME`.

Unlike in the shell, spaces around the `=` are allowed and usual.

## The conventional names

| variable | what it is for |
|---|---|
| `NAME` | what gets produced |
| `CC` | the compiler |
| `CFLAGS` | compilation flags (`-Wall`, `-I`, `-g`) |
| `LDFLAGS` | where to look for libraries (`-L`) |
| `LDLIBS` | which libraries to use (`-lm`) |
| `SRCS` | the source files |
| `OBJS` | the objects |

They are worth using: tools and people expect to find them.

## The four assignment operators

| operator | does |
|---|---|
| `=` | assigns, expanding **late** (when it is used) |
| `:=` | assigns, expanding **right away** |
| `?=` | assigns only if it has no value yet |
| `+=` | appends to the current value |

The difference between `=` and `:=` bites when one variable refers to another:

    A = 1
    B = $(A)
    A = 2           → $(B) is 2

    A = 1
    B := $(A)
    A = 2           → $(B) is still 1

In practice, `=` serves for nearly everything. `:=` is useful when the variable
comes from an expensive command and you do not want it run several times.

## Suffix substitution

    SRCS = a.c b.c c.c
    OBJS = $(SRCS:.c=.o)        → a.o b.o c.o

`$(VAR:old=new)` substitutes at the **end** of each word.

To change the path too, the pattern form:

    OBJS = $(SRCS:%.c=obj/%.o)  → obj/a.o obj/b.o obj/c.o

The `%` captures the name and comes back on the other side.

This is what lets you keep the file list **in one place**. Two parallel lists
always drift apart.

## += and conditions

    CFLAGS = -Wall -Wextra -Werror
    CFLAGS += -I includes

It separates the required flags from the project's own, which makes clear what
cannot be removed.

With conditionals:

    ifdef DEBUG
        CFLAGS += -g -fsanitize=address
        LDFLAGS += -fsanitize=address
    endif

And then `make DEBUG=1` compiles with sanitizers. Notice they have to be in the
compilation flags **and** the link flags.

A warning: if you switch modes, run `make re`. make compares file dates, not
variable values, so the old `.o` files are not recompiled just because you changed
a flag.

## Precedence

From strongest to weakest:

1. `override` in the Makefile
2. the command line (`make CFLAGS=...`)
3. the Makefile
4. the environment
5. make's built-in values

Without `override`, `make CFLAGS=` wipes out your flags. With
`override CFLAGS += ...`, it does not.

## wildcard: convenient and risky

    SRCS = $(wildcard *.c)

It discovers the sources instead of you listing them. The cost is that **you stop
controlling what goes into the compilation**: a forgotten draft `test.c` gets into
the build, and a missing file disappears without an error.

For 42, list the sources by hand. It gives you an explicit list of what the
project contains, which is exactly what you want at the defence.
