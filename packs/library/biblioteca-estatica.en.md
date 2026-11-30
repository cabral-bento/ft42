# Static libraries

## What a .a is

A `.a` file is an **archive of objects**: a container that joins several `.o`
files into one.

It is what libft produces. It is not a program — it does not run — it is a set of
functions ready to be linked into programs.

## Creating one

    ar rcs libtest.a a.o b.o

`ar` is the archiver. The three letters:

| letter | does |
|---|---|
| `r` | inserts or replaces the members |
| `c` | creates the archive without warning that it did not exist |
| `s` | writes the symbol index |

The `s` is what the linker needs to find the functions without walking
everything. In the old days you had to run `ranlib` after `ar` to generate it; the
`s` does that, and it is why you no longer see `ranlib`.

Notice that **it is not `cc` that archives**. `cc` compiles and links; `ar`
archives.

## In the Makefile

    NAME = libft.a

    $(NAME): $(OBJS)
    →   ar rcs $(NAME) $(OBJS)

It is the only line that tells a library's Makefile from an executable's.

## Using one

Two ways.

**By the file's path:**

    cc main.o libft.a -o program

**With -L and -l:**

    cc main.o -L. -lft -o program

`-L.` says "look for libraries in the current folder" and `-lft` says "use
`libft.a`". The `-l` adds the `lib` and the `.a` by itself — which is why all the
libraries are called `libsomething.a`.

## The order matters, and this surprises everyone

    cc main.o libft.a -o prog      works
    cc libft.a main.o -o prog      undefined reference

The linker reads the line **left to right**. When it meets a library, it takes
from it only the symbols still missing. If the library comes first, nothing is
missing yet, it is discarded, and the functions inside it show up as
non-existent.

**The rule: your objects first, then the libraries.**

## Inspecting

    ar -t libft.a           which objects it has inside
    nm libft.a              which symbols it defines and needs
    nm -u libft.a           only the ones it NEEDS (undefined)

`nm -u` is the tool for checking whether you used a forbidden function: it lists
everything your library expects somebody to give it. If `printf` shows up in a
project where it is not allowed, that is where you see it.

It is worth running before delivering.

## Static and dynamic

A **static** library (`.a`) is copied into the executable at link time. The
program gets bigger and becomes independent.

A **dynamic** one (`.so`) is loaded at runtime. The executable stays small but it
needs the `.so` present on the machine.

42 uses static ones, and it is the right choice for the course: there are no
installation dependencies, and the executable runs on any compatible machine.
