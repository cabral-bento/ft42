# Arrays

## Declaring

    int     numbers[10];
    char    letters[5];

An array is a contiguous block of memory with room for N values of the same type.
The size is fixed and has to be known at the declaration.

## Indices start at zero

    int a[5];       valid indices: 0, 1, 2, 3, 4

`a[5]` is **outside** the array. It is not a compile error — it is an access to
memory that is not yours.

This causes more bugs in C than anything else. The compiler does not check the
bounds; the program simply reads or writes where it should not.

## Out of bounds: what actually happens

It does not give an error. Sometimes it does not even segfault.

    int a[5];
    a[7] = 42;      writes into neighbouring memory

If that memory belongs to another variable, it changes value for no apparent
reason. The program seems to work and fails later, somewhere unrelated to the
cause.

That is why the sanitizers exist:

    cc -fsanitize=address -g main.c -o program

With that, an out-of-bounds access gives an immediate error, with the file and the
line. It is always worth it while you are developing.

## Initialising

    int a[5] = {1, 2, 3, 4, 5};
    int b[5] = {0};             all zero
    int c[] = {1, 2, 3};        size 3, inferred

`{0}` is the idiom for zeroing an array: the first element becomes 0 and the rest
are filled with zero by a rule of the language.

Without initialisation, a local array holds **rubbish** — whatever was at that
spot on the stack.

## Walking it

    i = 0;
    while (i < 5)
    {
        sum += a[i];
        i++;
    }

The size has to be known. An array **does not know** its own size: there is no
`a.length`.

That has an important consequence: when you pass an array to a function, you have
to pass the size too.

    int sum(int *a, int n)

## Array and pointer

In a function call, an array's name converts into the **address of the first
element**. The function receives a pointer, not a copy.

    void f(int a[]);        is the same as
    void f(int *a);

Two consequences:

**Changing the array inside the function changes the original.** There is no
copy.

**`sizeof` stops working.** Inside the function, `sizeof(a)` gives the size of a
pointer (8 bytes), not the array's. That is why the size has to travel in a
separate argument.

## Two-dimensional arrays

    int table[3][4];
    table[1][2] = 7;

The memory is contiguous: the three rows of four sit one behind the other.

To walk it, two nested loops — and the inner index has to be reset to zero
**inside** the outer loop.
