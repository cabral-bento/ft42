# Dynamic memory

## The malloc/free pair

    char *s = malloc(100);
    if (!s)
        return (NULL);
    ...
    free(s);

`malloc` asks the heap for bytes and returns the address. `free` gives them back.
Between the two, the memory is yours.

    #include <stdlib.h>

## ALWAYS check the return

    s = malloc(100);
    if (!s)
        return (NULL);

`malloc` returns `NULL` when it cannot. Using that NULL is an immediate segfault.

In practice it rarely fails in a small exercise — and that is why it gets
forgotten. But the 42 project tests **force `malloc` to fail** to see whether you
checked. It is one of the most common checks in the evaluation.

## The size in bytes, not in elements

    int     *a = malloc(sizeof(int) * 10);      10 ints
    char    *s = malloc(strlen(t) + 1);         the string and the terminator
    char    **v = malloc(sizeof(char *) * (n + 1));   n strings and the NULL

Three classic mistakes, all about size:

**Forgetting the terminator's `+ 1`.** `malloc(strlen(s))` reserves one byte too
few, and writing the `'\0'` corrupts the neighbouring memory. It is the number
one bug in `ft_strdup`, `ft_substr` and `ft_strjoin`.

**Using the wrong `sizeof`.** `sizeof(char)` is 1 and `sizeof(char *)` is 8. In
an array of pointers, the first reserves eight times less than you need.

**Forgetting the NULL's `+ 1`** in an array of strings.

Always use `sizeof(type)` instead of writing the number: the code stays correct on
any machine and says what it means.

## malloc does not clean

The memory comes with whatever was there. To have it zeroed:

    char *s = calloc(10, sizeof(char));

`calloc` takes **two** arguments — how many and of what size — and zeroes
everything. That is what `ft_calloc` does, and it is convenient for strings: the
terminator is already in place.

## Cleaning up when it fails halfway

    i = 0;
    while (i < n)
    {
        out[i] = malloc(10);
        if (!out[i])
        {
            while (i > 0)
                free(out[--i]);
            free(out);
            return (NULL);
        }
        i++;
    }

If the third allocation fails, the first two are already done. Returning NULL
without freeing them is a leak — and it is exactly what the tests look for.

It is worth writing a small cleanup helper and calling it from every error path.

## free: the rules

| | |
|---|---|
| `free(NULL)` | safe, does nothing |
| freeing twice | *double free*, corrupts the allocator |
| freeing something that did not come from `malloc` | undefined behaviour |
| using after the `free` | *use after free* |

The habit that avoids half of these:

    free(s);
    s = NULL;

Since `free(NULL)` is safe, a second `free` becomes harmless.

## Who frees?

It is a contract, and it has to be clear. A function that returns allocated memory
transfers the responsibility:

    /* The caller must free the result. */
    char *ft_strdup(const char *s);

When it is not clear, there are leaks or double frees. Document it in a comment.

## Finding the problems

    cc -fsanitize=address -g main.c -o program && ./program
    valgrind --leak-check=full ./program

The sanitizer gives the exact line and is fast. valgrind does not need a
recompile and shows the leaks with the stack they were allocated from.

Run one of the two before delivering any project that uses `malloc`.
