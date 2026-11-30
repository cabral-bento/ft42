# Makefile: automatic variables

## The three that matter

| variable | is |
|---|---|
| `$@` | the target's name |
| `$<` | the first dependency |
| `$^` | all the dependencies, with no repeats |

They only exist **inside a recipe**.

## $@ — the target

    $(NAME): $(OBJS)
    →   $(CC) $^ -o $@

`$@` is `program`. It gives the same result as `$(NAME)`, and it is better for two
reasons.

**It removes the number one cause of relink.** With `-o $@`, it is impossible for
the target to be called one thing and the recipe to produce another.

**It is the only way in a pattern rule.** A rule that serves many targets has no
fixed name to write.

## $< — the first dependency

    main.o: main.c libft.h
    →   $(CC) $(CFLAGS) -c $< -o $@

`$<` is `main.c`. The `libft.h` is in the list so make knows when to recompile,
but it does not go on the compilation line — and it should not: a header is not
compiled.

**The order of the dependencies matters here.** `main.o: libft.h main.c` would
compile the header, which is an error. The `.c` has to come first.

## $^ — all of them

    $(NAME): $(OBJS)
    →   $(CC) $^ -o $@

`$^` expands to the whole list, separated by spaces, with duplicates removed.

**Careful:** if the link rule also lists headers as dependencies, `$^` includes
them, and passing a `.h` to the linker is an error. That is why the link rule
depends on `$(OBJS)` and not on `$(SRCS)`.

## The others

| variable | is |
|---|---|
| `$+` | all the dependencies, **with** duplicates |
| `$?` | only the dependencies newer than the target |
| `$*` | the part the `%` captured in a pattern rule |

`$*` is useful when you need the name without the extension:

    %.o: %.c
    →   @echo Compiling $*

## Why the habit is worth it

Writing `-o $@` instead of `-o $(NAME)` saves nothing today. It saves when you move
to pattern rules, where there is no alternative — and it stops you having to
rewrite all the recipes at that point.
