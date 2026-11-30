# Declaring and calling functions

## The shape

    int add(int a, int b)
    {
        return (a + b);
    }

| part | is |
|---|---|
| `int` | the type it returns |
| `add` | the name |
| `(int a, int b)` | the parameters, with their types |
| `return` | returns the value and ends the function |

## void on both sides

    void print(char *s)         returns nothing
    int  count(void)            takes nothing

`count()` with empty parentheses works but means "parameters not specified" in old
C. Write `void`; it is what the Norm expects and it is unambiguous.

## The prototype

C reads files top to bottom. To call a function before it appears, you declare it
first:

    int add(int a, int b);          prototype: signature and a semicolon

    int main(void)
    {
        return (add(1, 2));
    }

    int add(int a, int b)           definition: the body
    {
        return (a + b);
    }

Without the prototype: `implicit declaration of function 'add'` — and with
`-Werror`, that is an error.

Prototypes live in a `.h` file, so they can be included by several `.c` files.

## Arguments are copies

    void f(int n)
    {
        n = 99;             changes the copy
    }

    int x = 1;
    f(x);                   x is still 1

C passes **by value**. The function receives a copy.

To change the original, you pass the address:

    void f(int *n)
    {
        *n = 99;
    }

    f(&x);                  now x is 99

That is why `ft_swap` takes `int *a, int *b` and not `int a, int b`.

## Arrays are the apparent exception

    void f(int a[])
    {
        a[0] = 99;          changes the original
    }

It is not an exception to the rule: what is copied is the **pointer** to the first
element. The function receives a copy of the address, and through it reaches the
real array.

## Return what was asked for

A function declared `int` has to return an `int` on **every** path:

    int f(int n)
    {
        if (n > 0)
            return (1);
    }                       the path for n <= 0 is missing

With `-Wall -Werror`, that is an error. Without it, the function returns rubbish.

## One function does one thing

The 42 Norm limits each function to **25 lines** and 4 parameters. It looks
arbitrary and has a concrete effect: it forces you to separate responsibilities.

When a function does not fit in 25 lines, it is nearly always doing two things
that could be two functions — and both become easier to test.
