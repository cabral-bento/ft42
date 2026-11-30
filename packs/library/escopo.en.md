# Scope and lifetime of variables

## Scope: where the name is visible

    void f(void)
    {
        int x;          visible only inside f
    }

    int g(void)
    {
        return (x);     error: x does not exist here
    }

A variable declared inside a function is **local** to it. Two functions can have
variables with the same name without touching each other.

## Lifetime: how long the value exists

    void f(void)
    {
        int x = 1;
    }                   here x stops existing

A local variable lives on the **stack**, and disappears when the function ends.
That has a consequence which is the cause of real bugs:

    char *bad(void)
    {
        char buffer[10] = "hi";
        return (buffer);        ← returns an address that is no longer valid
    }

`buffer` stops existing when the function leaves. The returned address points to
memory that will be reused by the next call.

The compiler warns with `-Wall`:
`function returns address of local variable`.

To return memory that outlives the function, you need `malloc`.

## Uninitialised holds rubbish

    int x;              whatever was at that spot on the stack
    int y = 0;          zero, guaranteed

Reading an uninitialised local variable is undefined behaviour. The bugs that come
from it are among the hardest to find, because sometimes the rubbish is zero and
the program seems to work.

The 42 Norm requires declaring everything at the top of the function, and in that
structure the habit is to declare above and assign right below:

    int     i;

    i = 0;

## static: the value survives

    int count(void)
    {
        static int n = 0;

        n++;
        return (n);
    }

A `static` variable inside a function is initialised **once** and keeps its value
between calls. Calling `count()` three times returns 1, 2, 3.

It does not live on the stack: it lives in an area that lasts the whole program.
The scope is still local — only that function sees it.

This is what `get_next_line` uses to remember what was left over from the
previous read.

## static on a file

    static int helper(int n)
    {
        return (n * 2);
    }

Outside a function, `static` means something else: the function or variable is
only visible **in this file**. It does not enter the `.o` as a public symbol, and
another file cannot call it.

It is the way to have auxiliary functions that do not pollute the project's name
space — and the 42 Norm requires a file's auxiliary functions to be `static`.

## Blocks

    if (x)
    {
        int temp = 1;       only exists inside these braces
    }

Any pair of braces creates a scope. A variable declared inside disappears at the
closing brace.
