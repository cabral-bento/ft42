# Looking inside a file

## cat — dump it on the screen

    cat notes.txt

Prints the whole file and gives you back the prompt.

The name comes from **concatenate**: give it several files and it prints them in
sequence.

    cat part1.txt part2.txt

That is what makes it useful in pipes, and it is also why `cat` on a big file
fills the screen with no way to scroll back.

## less — for big files

    less big-file.txt

Opens a viewer where you can move around:

| key | does |
|---|---|
| arrows, PageUp/PageDown | move |
| `/word` | search forwards |
| `n` | next match |
| `G` | go to the end |
| `g` | go to the start |
| `q` | **quit** |

`q` is the key beginners miss most. If you got stuck in a screen that ignores
Ctrl+C, try `q`.

`man` uses `less`, so these keys also work for reading manuals.

## head and tail — just the ends

    head -5 file       the first 5 lines
    tail -5 file       the last 5

With no number, they show 10.

`tail -f` follows a file live and prints new lines as they appear. That is how
you watch an error log while a program runs.

## wc — counting

    wc -l file     lines
    wc -w file     words
    wc -c file     bytes

One detail that confuses people: `wc -l file` prints the number **and the name**,
because it may be counting several files. For the number alone, use input
redirection: `wc -l < file`.

## When the file is not text

`cat` on a binary file dumps bytes that the terminal tries to read as control
characters, and the result is a terminal with the colours wrong or printing
garbage.

If that happens, the `reset` command puts the terminal back to normal.

To peek at a binary safely: `file thefile` says what it is, and `xxd thefile |
head` shows the bytes in hexadecimal.
