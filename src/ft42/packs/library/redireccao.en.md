# Redirecting input and output

## The three channels

Every program is born with three channels open:

| number | name | what it is for |
|---|---|---|
| 0 | stdin | input |
| 1 | stdout | results |
| 2 | stderr | error messages |

By default, 0 is connected to the keyboard and 1 and 2 to the screen.
Redirecting is connecting them to something else.

## The operators

| operator | does |
|---|---|
| `>` | sends stdout to a file, **erasing** what was there |
| `>>` | sends stdout to the end of the file |
| `<` | reads stdin from a file |
| `2>` | sends stderr to a file |
| `2>&1` | sends stderr wherever stdout is going |

## `>` erases, `>>` appends

    echo line1 > f.txt      f.txt has one line
    echo line2 > f.txt      f.txt has one line (the first one is gone)
    echo line3 >> f.txt     f.txt has two lines

`>` truncates the file to zero bytes **before** writing. It is the cause of a lot
of lost work.

A useful habit: while you are building a command with `>`, run it first with no
redirection at all and look at the screen to see what was going to be written.

## `<` and the difference that matters

    cat f.txt       cat receives a name and opens the file itself
    cat < f.txt     the shell opens the file and hands it over already open

The result looks the same, but the mechanics are not — and that explains
something confusing:

    wc -l f.txt       prints "3 f.txt"
    wc -l < f.txt     prints "3"

When you give the name, `wc` knows the name and shows it, because it may be
counting several files. With `<`, it receives an anonymous channel and has no
name to show.

The `<` form works with any command that reads from stdin, even those that do not
take file names — `tr`, for instance.

## Separating the errors

    cat exists.txt doesnotexist.txt 2> errors.txt

The contents go to the screen; the error message goes to the file.

The separation exists for a practical reason: **in a pipe, only stdout travels**.
So you process the results without error messages mixing into them, and you still
see those messages.

To put both in the same place:

    command > everything.txt 2>&1

**The order matters.** `2>&1` means "send channel 2 wherever channel 1 is going
**right now**", so it has to come after the `> everything.txt`. The other way
around, the errors would still go to the screen.

## /dev/null — the black hole

    command 2> /dev/null

`/dev/null` discards everything it receives. It is the way to silence errors
without creating files.

Use it with judgement. Silencing errors is hiding information, and when a script
does not work and does not say why, it is usually because somebody put a
`2> /dev/null` where they should not have.
