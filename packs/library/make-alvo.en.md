# Makefile: a target and its recipe

## The shape

    target: dependencies
    <TAB>recipe

A Makefile is a list of targets. Each one says **what to produce**, **what it is
made of**, and **how it is done**.

    program: main.c
    →   cc -Wall -Wextra -Werror main.c -o program

(the `→` is a tab)

## The tab is not negotiable

Every recipe starts with a **tab**, never with spaces. If you use spaces:

    Makefile:2: *** missing separator.  Stop.

The message says nothing about tabs, and that is why this error costs beginners so
much. It is make's oldest and most surprising rule, and it comes from 1976 — the
author later admitted it was a design mistake, but by then there were already too
many users to change it.

Variable definitions, by contrast, do **not** take a tab. Tabs are only for
recipes.

## The first target is the one that runs by default

`make` with no arguments runs the **first target in the file**. There is nothing
special about any name.

That is why practically every Makefile starts with `all`: not because `all` is
magic, but because it is in first place. If you put `clean` ahead of it, `make` on
its own starts cleaning.

Rule of thumb: always put the target that builds the project first.

## A target can have no recipe

    all: program

Perfectly valid: this target's job is only to gather dependencies. make builds
`program` and considers `all` done.

## A target can have no dependencies

    clean:
    →   rm -f *.o

Also valid. But it has a consequence: a target with no dependencies is only built
**if the file with its name does not exist**. That is what makes `.PHONY`
necessary.

## Several recipe lines

    $(NAME): $(OBJS)
    →   @echo Compiling $@
    →   @$(CC) $^ -o $@

Each line runs in a **separate shell**. That has an important consequence:

    →   cd another_folder
    →   pwd                 still in the original folder

To chain them, join with `&&` on the same line.

## @ and -

An `@` at the start of the line hides the command (it runs, but does not appear).
A `-` tells make to carry on even if the command fails.

    →   @echo compiling
    →   -rm -f file_that_might_not_exist

Use `@` with judgement: a Makefile that silences everything leaves you not knowing
which flags it compiled with when something goes wrong.
