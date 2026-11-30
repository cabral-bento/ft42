# Pointer arithmetic

## Adding to a pointer walks in elements, not in bytes

    int     a[5] = {10, 20, 30, 40, 50};
    int     *p = a;

    *p          10
    *(p + 1)    20
    *(p + 2)    30

`p + 1` does not add 1 to the address: it adds **the size of one `int`**, which
is 4 bytes. The compiler knows the type and does the sum.

With a `char *`, `p + 1` walks 1 byte. With an `int *`, 4. With a 24-byte
`struct`, 24.

## a[i] is sugar for *(a + i)

They are literally the same thing:

    a[2]        ≡    *(a + 2)
    p[2]        ≡    *(p + 2)

That is why a pointer can be indexed like an array, and an array can be used as a
pointer. In C there is not much difference between the two in an expression
context.

A curiosity that shows how literal it is: `2[a]` compiles and does the same,
because `*(2 + a)` equals `*(a + 2)`. Never write that, but it shows the
mechanics.

## Walking with the pointer

The two forms are equivalent:

    i = 0;
    while (s[i])
        i++;

    while (*s)
        s++;

The second moves the pointer itself. It is common in C code, and it has a trap:
after the loop, `s` no longer points at the start. If you need the start, save it
before:

    char *start = s;
    while (*s)
        s++;
    return (s - start);        ← the length

## Subtracting pointers gives a distance

    s - start

Subtracting two pointers of the same type gives **how many elements** there are
between them. That is how you compute a length without a counter.

It only makes sense inside the same array. Subtracting pointers from different
blocks is undefined behaviour.

## What you cannot do

**Add two pointers.** It has no meaning.

**Walk outside the array.** `p + 10` in an array of 5 is undefined behaviour,
even if you never read the value. In practice, reading or writing there is what
causes problems — and AddressSanitizer catches them.

**Do arithmetic on a `void *`.** The compiler does not know the element's size.
Convert to `char *` first, which is what all the `mem*` functions do.

## The memcpy idiom

    void *ft_memcpy(void *dst, const void *src, size_t n)
    {
        unsigned char       *d;
        const unsigned char *s;
        size_t              i;

        d = (unsigned char *)dst;
        s = (const unsigned char *)src;
        i = 0;
        while (i < n)
        {
            d[i] = s[i];
            i++;
        }
        return (dst);
    }

Three things worth noticing: the conversion to `unsigned char *` so it can walk
byte by byte, the `const` on the side that is not changed, and returning the
original `dst` — not the pointer that moved.
