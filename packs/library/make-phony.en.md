# Makefile: .PHONY and targets that are not files

## The problem

make treats targets as files. If a file called `clean` exists and the `clean`
target has no dependencies, make concludes it is up to date:

    $ make clean
    make: 'clean' is up to date.

And the recipe **does not run**. The person stares at the screen understanding
nothing.

This sounds absurd until it happens: a forgotten `clean` file, a folder called
`all`, a `test` left over from a draft.

## The solution

    .PHONY: all clean fclean re

`.PHONY` is a special target. It tells make: these names are not files, so never
compare dates — always run the recipe.

## Which ones to declare

All the ones that **do not produce** a file with their name. At 42 they are always
these:

    .PHONY: all clean fclean re bonus

And which ones **not** to declare: `$(NAME)`, `main.o`, `program`. Those are real
files, and it is precisely their dates that make needs in order to avoid work.

Declaring a file as `.PHONY` forces it to be rebuilt every time — that is, it
causes relink on purpose.

## The relink that comes from here

A phony target is **never up to date**. So if a file depends on a phony target,
that file is also always remade:

    $(NAME): $(OBJS) all        ← never do this

Rule: **never put a phony target as a dependency of a file.**

## When you really do need a phony as a dependency

It happens with subprojects: you want to call the subfolder's make every time (so
it can decide whether there is work), but you do not want to relink every time.

The solution is the **order-only** dependency, with `|`:

    $(LIBFT): | libft_build

    libft_build:
    →   @$(MAKE) -C libft

    .PHONY: libft_build

The `|` says: build this first, but **do not compare its date** to decide whether
I remake the target. make runs `libft_build`, and the decision to relink still
depends only on the `.a`'s real date.

The same technique works for folders:

    obj/%.o: %.c | obj

Without the `|`, the folder's date — which changes whenever anything is written
inside it — caused recompilations.

It is one of make's least known parts and one of the most useful.

## Where to put it

By convention, at the end of the Makefile, on one line. The position does not
matter to make.
