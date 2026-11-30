# Asking the system for help

## Nobody memorises this

No programmer memorises the options of every command. What you learn is **where
to look**, and the system carries its documentation with it — no internet
needed.

## man — the full manual

    man ls

Opens the manual page. You move with the arrows, search with `/word`, and quit
with **`q`**.

The structure of a `man` page is always the same:

| section | what it says |
|---|---|
| NAME | the name and one line |
| SYNOPSIS | how to invoke it |
| DESCRIPTION | what it does, and the options one by one |
| EXAMPLES | examples, when there are any |
| SEE ALSO | related commands |

The **SYNOPSIS** is the part worth learning to read:

    ls [OPTION]... [FILE]...

Square brackets mark what is optional. The `...` mean "one or more".

## --help — the summary

    ls --help

Prints a summary and gives you back the prompt. Shorter than `man`, and it works
on commands that have no manual page.

When the summary is long, combine it with `less`:

    ls --help | less

## Searching when you do not know the command's name

    man -k copy
    apropos files

They search the descriptions of every page. Useful when you know what you want
to do but not what it is called.

## The manual's sections

Some names exist in more than one place. `man printf` gives you the **command**
`printf`; the C **function** has the same name and lives in section 3:

    man 3 printf

The sections that matter to you:

| section | what it holds |
|---|---|
| 1 | terminal commands |
| 2 | system calls (`open`, `read`, `write`) |
| 3 | library functions (`malloc`, `printf`, `strlen`) |

This will be essential in libft: `man 3 strlen` gives you exactly the behaviour
you have to reproduce, including what happens in the strange cases.

## Reading the `man` is the skill

The difference between memorising commands and understanding the system is right
here. A well-read `man` answers questions that an internet search answers badly —
because the manual describes **the version you have installed**, not just any
one.
