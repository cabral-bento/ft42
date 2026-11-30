# Strings in C and the null terminator

## A string is a char array that ends in zero

    char s[] = "hi";

In memory:

    ['h']['i']['\0']
      0    1    2

That is **three** bytes, not two. The `'\0'` — the byte with value zero — marks
the end.

## The terminator is everything

In C there is no "string" type. There is a pointer to `char` and a convention: the
text ends at the first zero byte.

Every string function depends on that convention. `strlen` counts until it finds
the zero; `printf("%s")` prints until it finds the zero; `write` does not, because
it receives the size separately.

**A string with no terminator makes the functions read past the end** — until they
find a zero by accident, or until they crash.

## The most common allocation mistake

    char *copy = malloc(strlen(s));        WRONG
    char *copy = malloc(strlen(s) + 1);    right

`strlen` does not count the terminator. Forgetting the `+ 1` reserves one byte too
few, and writing the `'\0'` into that byte corrupts the neighbouring memory.

It is the number one bug in `ft_strdup`, `ft_substr` and `ft_strjoin`.

## '\0' is not '0' nor "0"

| written | is |
|---|---|
| `'\0'` | the zero byte, the terminator |
| `'0'` | the zero character, which is worth 48 |
| `"0"` | a two-byte string: `'0'` and `'\0'` |

Confusing the three gives silent bugs.

## Single and double quotes are different types

    char    c = 'a';        a char
    char    *s = "a";       a pointer to two bytes

`'a'` is a number. `"a"` is an array in memory.

## Literals are read-only

    char *s = "hi";
    s[0] = 'H';             undefined behaviour — segfault likely

A string literal lives in a read-only area of memory. To be able to change it, you
need a copy of your own:

    char s[] = "hi";        array on the stack, changeable
    s[0] = 'H';             works

The difference between `char *s = "..."` and `char s[] = "..."` is exactly this,
and it bites when you least expect it.

## Walking it

    i = 0;
    while (s[i] != '\0')
        i++;

Or, shorter, `while (s[i])`, because zero is false.

## Check before you use

    if (!s)
        return (NULL);

A function that receives a string checks whether the pointer is null.
`strlen(NULL)` does not return zero — it crashes.

The libft functions have to decide what to do with NULL, and the subject says what
is expected in each case. When it does not say, follow the real function's
behaviour: `man 3` describes it.
