# Makefile: pattern rules

## The shape

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

The `%` matches any name, and it matches **the same name** on both sides.

These two lines replace forty identical rules. It is the Makefile you will write
for the rest of the course.

## How it works

When make needs `a.o` and finds no explicit rule, it looks for a pattern rule that
fits. `%.o` fits `a.o` with `%` being `a`, and then the dependency `%.c` becomes
`a.c`.

This is where `$<` and `$@` go from convenience to necessity: in a rule that
serves any name, there is no fixed name to write.

## The % captures the path

    SRCS = main.c src/a.c src/b.c
    OBJS = $(SRCS:.c=.o)

    %.o: %.c
    →   $(CC) $(CFLAGS) -c $< -o $@

To build `src/a.o`, `%` is `src/a` — the whole path, not just the name. You do not
need one rule per folder.

And the substitution `$(SRCS:.c=.o)` still works, because it only swaps the suffix
and leaves the path alone.

## Fixed dependencies beyond the pattern

    %.o: %.c $(HEADER)
    →   $(CC) $(CFLAGS) -c $< -o $@

`$<` is still the `.c`, because it is the first dependency.

This form is the usual one at 42 and it has an honest limitation: it declares that
**all** the objects depend on **all** the headers. With three headers, changing one
recompiles everything.

It is conservative and correct — it never compiles against an old header — but it
recompiles more than necessary. The exact solution is `-MMD`.

## Objects in a subfolder

    OBJS = $(SRCS:%.c=obj/%.o)

    obj/%.o: %.c
    →   @mkdir -p obj
    →   $(CC) $(CFLAGS) -c $< -o $@

Two things:

**The substitution with `%`.** `$(SRCS:.c=.o)` only swaps the suffix; to change
the path too you need the `%` form, which captures the name and puts it back on
the other side.

**The folder has to exist.** The compiler does not create folders: `-o obj/main.o`
fails with `No such file or directory`. Hence the `mkdir -p` in the recipe.

## make already has a built-in rule

make knows `%.o: %.c` out of the box, so a minimal Makefile would even work
without yours.

But the built-in rule uses **its** flags, not yours, and a 42 project has to
compile with `-Wall -Wextra -Werror`. Always write your own.

To see the built-in rules: `make -p`.

## Suffix rules: do not use them

You will see this in old code:

    .c.o:
    →   $(CC) -c $<

It is the prehistoric form of the same thing. It works, but it is less clear and
less flexible. Use `%.o: %.c`.
