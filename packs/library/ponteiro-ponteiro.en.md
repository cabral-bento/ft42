# Pointers to pointers

## Two asterisks, two levels

    char **table;

It reads: pointer to pointer to `char`. In practice: **an array of strings**.

    char **argv
      │
      ├── argv[0] ──→ ['.']['/']['p']...['\0']
      ├── argv[1] ──→ ['h']['i']['\0']
      └── argv[2] ──→ NULL

`argv[1]` is a `char *` — a string. `argv[1][0]` is a `char` — the first letter.

## Where it shows up

**`main`'s `argv`.** The first time you meet it.

**`ft_split`'s return.** It returns an array of strings, terminated with NULL.

**Changing a pointer inside a function.** To change an `int`'s value, you pass
`int *`. To change a `char *`'s value, you pass `char **`:

    void release(char **p)
    {
        free(*p);
        *p = NULL;          ← the caller's pointer becomes NULL
    }

    release(&s);

That is why `ft_lstadd_front` takes `t_list **lst`: it has to be able to change
the list's head pointer.

## The NULL terminator

An array of strings does not know its size, just as a string does not know its
length. The convention is the same: **it ends in a NULL**.

    i = 0;
    while (table[i])
    {
        use(table[i]);
        i++;
    }

That is why `ft_split` has to put a NULL at the end, and why `argv` has
`argv[argc] == NULL`.

## Allocating an array of strings

    char **create(int n)
    {
        char    **out;
        int     i;

        out = malloc(sizeof(char *) * (n + 1));     ← +1 for the NULL
        if (!out)
            return (NULL);
        i = 0;
        while (i < n)
        {
            out[i] = malloc(10);
            if (!out[i])
                return (free_all(out, i));          ← clean what is already done
            i++;
        }
        out[n] = NULL;
        return (out);
    }

Three things people always get wrong:

**The `+ 1` in the array of pointers**, to fit the NULL.

**The `sizeof(char *)` and not `sizeof(char)`.** That is 8 bytes against 1, and
using the wrong one reserves eight times less space than you need.

**Cleaning up when it fails halfway.** If the third allocation fails, the first two
are already done. Returning NULL without freeing them is a memory leak — and it is
exactly what the failing-`malloc` tests look for.

## Freeing

    void release(char **table)
    {
        int i;

        i = 0;
        while (table[i])
        {
            free(table[i]);         ← each string first
            i++;
        }
        free(table);                ← then the array
    }

**The order matters.** If you free `table` first, you lose the strings' addresses
and can no longer free them: a guaranteed leak.

## Three asterisks

They exist, and they nearly always mean the data structure is wrong. If you reach
`char ***`, it is worth stopping and thinking about a `struct`.
