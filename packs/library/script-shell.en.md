# Writing a shell script

## The three steps

A script is a file with commands inside.

**1. Write it**, with the shebang on the first line:

    #!/bin/bash
    echo hi

**2. Give it permission:**

    chmod +x run.sh

**3. Run it:**

    ./run.sh

## The shebang

`#!/bin/bash` tells the system which program interprets the file. The two
characters `#!` have to be the **first** in the file, with no space before them.

Without a shebang, the behaviour depends on whoever calls the script. Always put
one.

## Arguments

| variable | is |
|---|---|
| `$0` | the script's own name |
| `$1`, `$2`, … | the first, second, … argument |
| `$#` | how many arguments were passed |
| `"$@"` | all of them, each one separate |
| `"$*"` | all of them, as a single word |

Use `"$@"` nearly always: it keeps every argument intact, even with spaces.

## Conditions

    if [ -f "$1" ]; then
        echo exists
    else
        echo "does not exist"
    fi

**The spaces inside the square brackets are required.** `[` is not syntax: it is
a **command**. `[ -f x ]` is the command `[` with the arguments `-f`, `x` and
`]`. That is why `[-f "$1"]` gives `command not found`, and it is the most common
mistake of people starting to write scripts.

File tests:

| test | true when |
|---|---|
| `-f f` | exists and is a regular file |
| `-d f` | exists and is a folder |
| `-e f` | exists, whatever it is |
| `-r`, `-w`, `-x` | is readable, writable, executable |

Text and number tests:

| test | compares |
|---|---|
| `[ "$a" = "$b" ]` | equal text |
| `[ "$a" -eq "$b" ]` | equal numbers |
| `-lt -gt -le -ge -ne` | less, greater, … |
| `[ -z "$a" ]` | empty |
| `[ -n "$a" ]` | not empty |

And `fi` is `if` backwards. The same trick shows up elsewhere.

## Loops

    for n in 1 2 3 4 5; do
        echo "$n"
    done

The list can come from many places: literal, from a pattern (`for f in *.txt`),
from a command (`for n in $(seq 1 5)`), or from the arguments (`for a in "$@"`).

To read a file line by line:

    while IFS= read -r line; do
        echo "$line"
    done < file

The three details are not decoration: `IFS=` stops leading and trailing spaces
being trimmed, `-r` stops backslashes being interpreted, and `done < file` feeds
`read` on each turn. It is always written this way.

## Exit codes

Every command returns a number: `0` is success, anything else is failure. It
lands in `$?`.

    command && echo ok        runs the echo only if it succeeded
    command || echo failed    runs the echo only if it failed

And in your script, `exit 1` ends with an error.

## Three habits that make the difference

**Validate the arguments first.** `[ "$#" -ne 1 ]` before touching `$1`.

**Errors go to stderr:** `echo "error: ..." >&2`. That way whoever redirects the
output still sees the errors.

**Put `set -euo pipefail` after the shebang.** It stops at the first error
(`-e`), refuses undefined variables (`-u`), and detects failures in the middle of
a pipe (`-o pipefail`). It turns silent failures into visible ones.
