# Pointers

## A pointer holds an address

    int     n = 42;
    int     *p = &n;

| written | means |
|---|---|
| `&n` | the **address** of `n` |
| `int *p` | `p` is a pointer to `int` |
| `*p` | the **value** at that address |

In memory:

    n at 0x7ffd1000:  [42]
    p at 0x7ffd1008:  [0x7ffd1000]  ──→ points at n

`*p` is 42. And `*p = 99` changes `n`.

## The asterisk has two meanings

This confuses everyone, and it is worth separating:

    int *p;         in the DECLARATION: "p is a pointer"
    *p = 5;         in USE: "the value pointed at by p"

They are the same symbol with two different roles. That is why one writes
`int *p` and not `int* p`: the `*` binds to the name, not to the type. In a
declaration of two, you can see why:

    int *a, b;      a is a pointer, b is a plain int

## What they are for

**Changing the original inside a function.** C passes everything by value, so a
function receives copies. To change what the caller has, you take the address:

    void double_it(int *n)
    {
        *n = *n * 2;
    }

    double_it(&x);

That is why `ft_swap` takes `int *a, int *b`.

**Working with arrays and strings.** An array's name converts into the address of
the first element, and that is how a string reaches a function.

**Returning memory that outlives the function**, with `malloc`.

## NULL: the pointer that points at nothing

    char *s = NULL;

`NULL` is the invalid pointer by convention. Following a null pointer — `*s` — is
an immediate segfault.

That is why the most important idiom in C is checking before using:

    if (s == NULL)
        return (NULL);

Or, shorter, `if (!s)`, because `NULL` is false.

And with the short-circuit of `&&`, this fits on one line:

    if (!s || !s[0])
        return (0);

If `s` is NULL, the right-hand side is never evaluated.

## void *: a pointer with no type

    void *memset(void *s, int c, size_t n);

`void *` is an address without saying what for. It serves functions that work
with raw memory, whatever it holds.

You cannot do `*p` on a `void *` — the compiler does not know how many bytes to
read. You convert first:

    unsigned char *q = (unsigned char *)s;

That is what all libft's `mem*` functions do on their first line.

## The three mistakes that cost most

**Following NULL.** Immediate segfault. Always check.

**Following freed memory.** After `free(p)`, `p` still holds the address, but the
memory is no longer yours. It is called *use after free*.

**Returning the address of a local variable.** It stops existing when the function
leaves.

All three are detected by AddressSanitizer:

    cc -fsanitize=address -g main.c -o program

It is always worth it while you are developing.
