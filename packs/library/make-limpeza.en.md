# Makefile: clean, fclean and re

## The 42 convention

| target | deletes |
|---|---|
| `clean` | the objects (`.o`) |
| `fclean` | the objects **and** the final target |
| `re` | everything, and rebuilds |

## clean

    clean:
    →   rm -f $(OBJS)

**The `-f` matters.** Without it, `rm` fails when the file does not exist, make
sees a failed command and stops with an error. And `make clean` twice in a row is
a perfectly normal thing to do.

`clean` leaving the executable looks odd, but it has its logic: it is for freeing
space or forcing a recompile while keeping a binary that works.

## fclean

    fclean: clean
    →   rm -f $(NAME)

`fclean` **depends** on `clean`, so make runs `clean` first and `fclean` only
deletes what is left. This avoids repeating the object list in two places — and
repeated lists always drift apart.

The `f` comes from *full*.

**The fclean test:** after `make && make fclean`, `git status` has to be as clean
as it was before. If anything is left over, the `fclean` is incomplete.

## re

    re: fclean all

No recipe: the two dependencies do the work.

**A warning worth knowing.** make can build dependencies in parallel (`make -j`),
and in that case this is a race: `all` can start before `fclean` has finished and
delete what was already built.

With `make -j` it breaks non-deterministically — sometimes it works, sometimes it
does not. The robust version forces the order:

    re:
    →   $(MAKE) fclean
    →   $(MAKE) all

For 42, `re: fclean all` is accepted and it is what nearly everyone writes. But if
one day you see a `re` failing randomly, now you know why.

## Do not forget the bonus

If the project has a bonus part with its own sources, `clean` has to delete **the
objects from both lists**:

    clean:
    →   rm -f $(OBJS) $(BONUS_OBJS)

It is a common oversight: you run `make bonus`, then `make clean`, and the bonus's
`.o` files are left behind.

## And in the subfolders

If the project uses a subproject, `clean` and `fclean` have to go down into it:

    clean:
    →   rm -f $(OBJS)
    →   $(MAKE) -C libft clean

Otherwise `fclean` leaves `libft.a` and libft's `.o` files behind.

## Declare them as .PHONY

None of these targets produces a file with its name, and that brings a problem
`.PHONY` solves.
