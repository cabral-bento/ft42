# Makefile: subfolders and recursive make

## Calling make from another folder

    $(LIBFT):
    →   $(MAKE) -C libft

From ft_printf onwards, your projects use libft as a subproject, and it has its own
Makefile.

## -C enters the folder

`-C libft` changes into the folder and runs make there. It is better than
`cd libft && make` because each recipe line is a new shell and the `cd` does not
persist between lines.

## $(MAKE) and not make

Always use the variable, never the literal word. Two reasons:

**It respects the right executable** when there is more than one make installed.

**It passes the parent's options to the child** — in particular the `-j` for
parallelism. With a literal `make`, a `make -j8` would lose the parallelism in the
subfolders.

## The complete project

    NAME = program
    LIBFT = libft/libft.a
    OBJS = $(SRCS:.c=.o)

    all: $(NAME)

    $(NAME): $(OBJS) $(LIBFT)
    →   $(CC) $(OBJS) $(LIBFT) -o $@

    $(LIBFT):
    →   @$(MAKE) -C libft

    clean:
    →   rm -f $(OBJS)
    →   @$(MAKE) -C libft clean

    fclean: clean
    →   rm -f $(NAME)
    →   @$(MAKE) -C libft fclean

`clean` and `fclean` **have to go down** into the subfolder, otherwise `fclean`
leaves `libft.a` and libft's objects behind, and `git status` does not come out
clean.

## The order on the link line

    $(CC) $(OBJS) $(LIBFT) -o $@

**Objects first, libraries after.** The linker reads the line left to right and,
when it meets a library, only takes from it the symbols still missing.

If the library comes first, nothing is missing yet, it is discarded, and you get
`undefined reference` to functions that are clearly inside it.

It is one of the mistakes that wastes most time, because the message does not hint
at the cause.

## This model's limitation

    $(LIBFT):
    →   @$(MAKE) -C libft

This target has no dependencies, so make only builds it if the `.a` does not
exist. If you touch a `.c` inside `libft/`, the outer make **does not notice**.

Two solutions, both with a cost:

**Declare the target as `.PHONY`.** The inner make then gets called every time and
decides for itself whether there is work. Cost: `$(NAME)` relinks every time,
because it depends on a phony.

**An order-only dependency**, which solves both:

    $(LIBFT): | libft_build

    libft_build:
    →   @$(MAKE) -C libft

    .PHONY: libft_build

The `|` makes make run `libft_build` without comparing its date to decide whether
to remake the target. The decision to relink still depends only on the `.a`'s real
date.

## There is no perfect solution

Recursive make has known limitations: the outer make does not see the inner one's
dependency graph, so it cannot make informed decisions nor parallelise well.

Big projects use a single Makefile that knows the whole tree. For 42, recursive is
what the subjects assume and it is enough — you just need to know where the limits
are.
