# Writing to the screen with write

## The call

    #include <unistd.h>

    write(1, "hi\n", 3);

Three arguments: **where to**, **what**, **how many bytes**.

    ssize_t write(int fd, const void *buf, size_t count);

## The first argument is a descriptor

| number | is |
|---|---|
| 0 | stdin |
| 1 | stdout — the screen |
| 2 | stderr — the errors |

`write(1, ...)` writes to the screen. `write(2, ...)` writes to the errors, which
is the right thing for error messages: that way whoever redirects the output still
sees them.

## The third argument counts bytes

    write(1, "hi\n", 3);

Three, not two: `h`, `i` and the newline. The `\n` is **one** character.

Counting by hand is a source of mistakes. For a string, use the length:

    write(1, s, strlen(s));

And for one character:

    write(1, &c, 1);

The `&` is required: `write` wants an address, and `c` is a value. Without the
`&`, the compiler complains — and rightly so.

## What write returns

It returns how many bytes it wrote, or `-1` on error.

That matters in `ft_printf`, which has to return the number of characters
printed. You add up each `write`'s return, and `-1` propagates as a failure:

    n = write(1, s, len);
    if (n == -1)
        return (-1);

## write has no buffer. printf does.

This is the difference that confuses most, and it gives bugs that are hard to
see.

`printf` accumulates what you write in a buffer and only hands it to the system
when the buffer fills, when a `\n` appears, or when the program ends. `write`
hands it over immediately.

Mixing the two in the same program produces output **out of order**:

    printf("A");
    write(1, "B", 1);
    printf("C");

It prints `BAC`: the `B` comes out at once, and the `A` and the `C` sit in the
buffer until the end.

That is why you cannot compare an `ft_printf` with the real `printf` in the same
process. To compare, each one runs in its own process, or you call
`fflush(stdout)` before each `write`.

## Why 42 uses write

In the first projects, `printf` is not allowed. The reason is pedagogical:
`printf` does formatting, number conversion and buffer management — and those are
exactly the things you will be asked to write yourself, in `ft_printf`.

With `write`, you start from the simplest operation there is: handing bytes to
the system.
