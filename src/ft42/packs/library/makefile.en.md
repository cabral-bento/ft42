# Makefile: a whole project

## The template

    NAME = program
    CC = cc
    CFLAGS = -Wall -Wextra -Werror
    SRCS = main.c a.c b.c
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS)
    →   $(CC) $(OBJS) -o $@

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

    clean:
    →   rm -f $(OBJS)

    fclean: clean
    →   rm -f $(NAME)

    re: fclean all

    .PHONY: all clean fclean re

Twenty lines. Change the `NAME`, the `SRCS`, and the link line — and it serves any
project in the course.

## For a library

Only the target's line changes:

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

With `NAME = libft.a`. `ar` is the archiver: `r` inserts, `c` creates without
warning, `s` writes the symbol index the linker needs.

A `.a` is just a container of `.o` files. You see the contents with `ar -t` and
the symbols with `nm`.

## The checklist before delivering

| check | how |
|---|---|
| compiles with the right flags | `-Wall -Wextra -Werror` present |
| does not relink | `make && make` — the second time does nothing |
| `clean` deletes the objects | `make clean && ls *.o` gives nothing |
| `fclean` cleans everything | `make && make fclean && git status` clean |
| `re` works | rebuilds from scratch |
| `.PHONY` declared | `all clean fclean re` and `bonus` if there is one |
| subfolders | `clean` and `fclean` go down into them |
| sources | listed by hand, no `wildcard` |

If this passes, the Makefile will not be a problem at the defence.

## The three causes of relink

**1. The target's name is not the file the recipe creates.** Always use `-o $@`.

**2. A dependency that is remade every time.** A `.PHONY` target as a
dependency of a file: a phony is never up to date, so neither is the file.

**3. A folder as a dependency.** A folder's date changes whenever anything is
written inside it. Use `|` to make it an order-only dependency.

## Two targets in the same Makefile

    all: program

    program: main.o common.o
    →   $(CC) $^ -o $@

    test: test.o common.o
    →   $(CC) $^ -o $@

`common.o` is a dependency of both and is compiled **only once**: make builds each
target at most once per run.

`test` being outside `all` is deliberate: `make` builds the project, and whoever
wants the tests asks for `make test`. If it were in `all`, the moulinette would
compile your tests.

That is how `bonus` works: a second target, outside `all`.

## When a recipe fails

make stops at the first recipe that fails and exits with a non-zero code. The
objects already built stay — the build is left halfway, and running `make` again
continues from where it stopped.

That means the presence of some `.o` files does not mean the build went well.

`make -k` carries on despite the errors, to see every file with a problem at once.
Useful after a big change.

## Automatic dependencies

    CFLAGS = -Wall -Wextra -Werror -MMD
    DEPS = $(OBJS:.o=.d)
    ...
    -include $(DEPS)

`-MMD` makes the compiler write, next to each `.o`, a `.d` with the **real**
header dependencies. The `-include` brings those rules into the Makefile.

The hyphen is essential: on the first compile the `.d` files do not exist yet, and
without it make would fail.

It is the difference between recompiling everything when you touch any header and
recompiling only what really includes it. And there is no chance of forgetting to
declare a header.
