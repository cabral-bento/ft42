# Makefile: compiling separate objects

## Two stages instead of one

    cc -c main.c -o main.o      compiles: .c becomes .o
    cc main.o util.o -o prog    links: .o files become an executable

The `-c` stops the compilation halfway and produces an **object file**: machine
code with holes where the functions from other files should be.

The link joins the `.o` files, fills the holes, and produces the executable.

## Why it is worth it

It looks like extra work and it is exactly the opposite.

With a single target compiling everything at once, changing one line recompiles
**all** the files. In a project of 40, that is 40 compilations for one change.

With separate objects, make recompiles only the file that changed and links again.
It is the difference between a second and half a minute, multiplied by every time
you run `make` in a day.

## The structure

    program: main.o util.o
    →   cc main.o util.o -o program

    main.o: main.c
    →   cc -Wall -Wextra -Werror -c main.c -o main.o

    util.o: util.c
    →   cc -Wall -Wextra -Werror -c util.c -o util.o

The graph has three levels, and that is what allows selective recompilation.

## Each .o depends only on its own .c

This is the point people get wrong most often:

    main.o util.o: main.c util.c      WRONG

That says "both objects depend on both sources", which is true in a loose sense
and useless in practice: touching one file recompiles both.

## The list in a variable

    SRCS = main.c util.c
    OBJS = $(SRCS:.c=.o)

`$(VAR:old=new)` substitutes at the end of each word. `OBJS` becomes derived, and
the two lists can no longer drift apart.

Adding a file to the project becomes one word in `SRCS`.

For long lists, continuation with `\`:

    SRCS = ft_strlen.c \
           ft_strdup.c \
           ft_split.c

The backslash has to be the **last** character on the line. One space after it and
make stops recognising it.

## The flags are not the same in both stages

The link does not need `-Wall -Wextra -Werror`: those flags are for compiling
code, and at that stage there is no code left to compile. It does no harm to leave
them, but they serve no purpose.

The libraries (`-lm`, `-lpthread`), on the other hand, only make sense at the
link, and they have to go at the **end** of the line.

## One rule per object is repetitive

With 40 files it would be 40 identical rules. The pattern rule solves that in two
lines.
