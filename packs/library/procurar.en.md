# Searching for text and for files

## Two commands, two different questions

    grep    searches INSIDE files
    find    searches for files

It is the distinction that confuses people most at the start. "Where is the word
TODO?" is `grep`. "Where is the file main.c?" is `find`.

## grep

    grep pattern file
    ls | grep .txt

Prints the lines that match.

The options worth knowing by heart:

| option | does |
|---|---|
| `-i` | ignores upper and lower case |
| `-v` | inverts: shows what does **not** match |
| `-n` | shows the line number |
| `-c` | counts instead of showing |
| `-w` | whole words only |
| `-r` | goes down through subfolders |

The everyday combination:

    grep -rn TODO .

searches everything from here and shows file and line, so you can jump straight
there.

## Regular expressions, the minimum

| symbol | means |
|---|---|
| `^` | start of line |
| `$` | end of line |
| `.` | any one character |
| `*` | zero or more of the previous |
| `[abc]` | one of these |

    grep -v '^#' config.txt

shows the lines that do not **start** with `#`. Without the `^`, it would also
hide `port=80 # comment`, which is configuration, not a comment.

**Put the pattern in single quotes.** Otherwise the shell tries to interpret the
symbols before `grep` sees them.

## find

    find . -name '*.txt'
    find . -type d
    find /tmp -size +1M

The form is `find <where> <conditions>`.

| condition | filters |
|---|---|
| `-name 'pattern'` | by name |
| `-type f` / `-type d` | files / folders |
| `-size +1M` | bigger than 1 MB |
| `-mtime -7` | modified in the last 7 days |
| `-empty` | empty ones |

The order in which `find` walks the tree is not guaranteed. When you need a
predictable result, add `| sort`.

## Putting the two together

    find . -name '*.c' | xargs grep -n TODO

`xargs` turns lines of input into arguments of a command. It solves the mismatch
between commands that read from stdin and commands that only take arguments.

With names that may contain spaces, the safe form uses the zero byte as the
separator:

    find . -name '*.c' -print0 | xargs -0 grep -n TODO
