# Stack and heap

## Two areas of memory, with different rules

| | stack | heap |
|---|---|---|
| who manages it | the compiler | you |
| lifetime | until the function leaves | until you `free` |
| size | small (around 8 MB) | limited by the machine |
| speed | very fast | slower |
| how you use it | `int x;` | `malloc` |

## The stack

Every function call pushes a **frame**: the local variables, the arguments, and
the return address. When the function ends, the frame is popped.

    void f(void)
    {
        int x = 1;      lives in f's frame
    }                   disappears here

It is fast because it is only moving a pointer. And it is automatic: there is no
way to forget to free it.

The limitation is the lifetime. The address of a local variable stops being valid
when the function leaves:

    char *bad(void)
    {
        char buffer[10];
        return (buffer);        ← invalid
    }

## Stack overflow

The stack is small. Two ways to exhaust it:

**Endless recursion.** Each call pushes a frame; with no stopping case, the stack
fills.

    void f(void) { f(); }       stack overflow

**Enormous local arrays.**

    void f(void)
    {
        int huge[10000000];     10 MB on the stack: it bursts
    }

For big data, the heap.

## The heap

    char *s = malloc(100);
    ...
    free(s);

You ask for a block, you use it, you give it back. The block lives until the
`free`, regardless of which functions came and went.

This is what lets a function return memory:

    char *good(void)
    {
        char *s = malloc(10);

        if (!s)
            return (NULL);
        s[0] = '\0';
        return (s);           ← valid: the memory is on the heap
    }

**Whoever receives it becomes responsible for freeing it.** It is an implicit
contract, and it is worth documenting: "the caller must free the result".

## The heap's problems

**Memory leak.** Allocating and not freeing. The program grows until the memory
runs out. In an exercise you do not notice; on a server that runs for months, it
kills the machine.

**Double free.** Freeing the same block twice. It corrupts the allocator's
internal structures and the program aborts, often far from the cause.

**Use after free.** Using the pointer after the `free`. The address is still
there, the memory is not yours any more.

The habit that avoids the last two: **set the pointer to NULL after freeing.**

    free(s);
    s = NULL;

`free(NULL)` is safe and does nothing, so a double free becomes harmless.

## How they are found

    cc -fsanitize=address -g main.c -o program
    ./program

    valgrind --leak-check=full ./program

The sanitizer is faster and gives the exact line. valgrind does not need a
recompile and finds more kinds of problem. Use both.

## Where the other things live

Besides the stack and the heap, a program has:

- the **code** area, read-only;
- the **constants**, including the string literals — that is why
  `char *s = "hi"; s[0] = 'H';` crashes;
- the **global and `static`** variables, which last the whole program.
