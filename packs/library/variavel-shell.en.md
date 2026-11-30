# Shell and environment variables

## Reading and setting

    name=value          set
    echo "$name"        read

**No spaces around the `=`.** `name = value` is read as the command `name` with
two arguments, and gives `command not found`. It is the most common mistake.

## The ones that already exist

| variable | holds |
|---|---|
| `HOME` | your home folder |
| `USER` | your username |
| `PWD` | the current folder |
| `PATH` | where the shell looks for programs |
| `SHELL` | which shell you are using |

To see them all: `env`.

## Always quote

    echo "$name"        correct
    echo $name          risky

If the value has spaces, without quotes the shell splits it into several
arguments. With a file called `my own file.txt`:

    f="my own file.txt"
    rm $f               tries to delete three files: "my", "own", "file.txt"
    rm "$f"             deletes the right file

This is the source of an enormous number of bugs in scripts, and the rule is
simple: **double quotes on every variable expansion**, always.

## Single and double quotes

| form | expands variables? |
|---|---|
| `"$name"` | yes |
| `'$name'` | no — prints `$name` literally |

Single quotes are useful when you want the `$` to reach another program intact —
in a `grep` pattern or an `awk` program, for example.

## The braces

    $name       works
    ${name}     also, and is required when text follows

    f=report
    echo "$f_final"      looks for the variable "f_final" — empty
    echo "${f}_final"    prints "report_final"

## Capturing a command's output

    total=$(ls | wc -l)
    echo "There are $total files"

`$(command)` runs the command and replaces the expression with its output. It is
called *command substitution*.

Trailing newlines are removed, which is normally what you want.

You will see the old form `` `command` `` in old scripts. It does the same, but
it cannot be nested and it is easily confused with quotes. Use `$( )`.

## Arithmetic

    n=$((n + 1))
    half=$((total / 2))

`$(( ))` does sums with **integers**. For decimals you need `bc` or `awk` — the
shell has no floating point.

## export and child processes

    name=value          only this shell sees it
    export name=value   the programs it launches see it too

Without `export`, the variable is local to the shell. With `export`, it enters the
**environment** and is inherited by everything you run from there.

That is why it is called an "environment variable": it is the part that travels
to the children.
