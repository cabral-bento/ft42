# Makefile: dependencies and file dates

## make's central idea

    program: main.c
    →   cc -Wall -Wextra -Werror main.c -o program

What comes after the colon are the **dependencies**: the files the target is made
of.

With that, make compares the **modification dates**. If `program` exists and is
newer than `main.c`, there is nothing to do:

    make: 'program' is up to date.

This is **the** idea of make. Everything else is detail.

## Two rules that follow from it

**The target's name has to be the file the recipe creates.** Otherwise make cannot
find it to compare the date, and recompiles every time.

    prog: main.c
    →   cc main.c -o program       ← creates "program", not "prog"

make looks for a file called `prog`, never finds it, and redoes the work on every
run. It is called *relink*.

**Running `make` twice in a row should do nothing.** It is the simplest test of a
correct Makefile, and it is grounds for failing the defence when it does not hold.

## With no dependencies, the target never updates

    program:
    →   cc main.c -o program

This does **not** relink: a target with no dependencies is only built if the file
does not exist.

But it has a worse problem, because it is silent: you touch `main.c`, you run
`make`, and it does nothing. It compiled the first time and then ignores all your
changes.

## Chained dependencies

    program: main.o util.o
    main.o: main.c
    util.o: util.c

make builds a **graph** and walks it bottom up:

    program  ←  main.o  ←  main.c
             ←  util.o  ←  util.c

You declare the relations; it is make that works out the order of execution. That
is why the order of the rules in the file does not matter — only the first one,
which is the default target.

## A target can depend on another target

    report.txt: data.txt
    data.txt:
    →   echo 1 > data.txt

`data.txt` is built first, even though it appears later in the file.

## When the dependency does not exist

    make: *** No rule to make target 'missing.c', needed by 'program'.  Stop.

make stops with an error, which is the right behaviour: better to fail than to
build on top of something incomplete.

The message is one of make's most useful, because it says both things — what is
missing and who needs it. In a big project, it is nearly always a misspelt name in
the source list.

## A missing file counts as old

make treats a file that does not exist as infinitely old: it has to be built. But
**only that one**.

Delete a `.o` at random, run `make`, and check that only that one comes back. If
they all come back, you have extra dependencies somewhere.
