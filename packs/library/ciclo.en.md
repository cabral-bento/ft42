# Loops

## while

    while (condition)
    {
        body();
    }

It tests, runs, repeats. If the condition is false the first time, the body never
runs.

It is the loop the 42 Norm favours, and the one you will see in nearly all the
course's code.

## C's most common loop

    i = 0;
    while (s[i] != '\0')
        i++;

Walking a string to the terminator. It is literally `strlen`, and the pattern
repeats dozens of times in one project.

It is also written `while (s[i])`, because `'\0'` is worth zero and zero is
false. The two forms are equivalent; the second is shorter and more used.

## for

    for (i = 0; i < n; i++)
        body();

It joins the three parts — initialisation, condition, advance — on one line. It
is the same as:

    i = 0;
    while (i < n)
    {
        body();
        i++;
    }

The 42 Norm **forbids `for`** in the C projects. Not because it is worse: it is
to force you to see the loop's structure separately. Use `while`.

## do while

    do
    {
        body();
    } while (condition);

It runs the body **before** testing, so it executes at least once. Rare, and also
outside the Norm.

## break and continue

    while (s[i])
    {
        if (s[i] == c)
            break;          leaves the loop
        if (s[i] == ' ')
        {
            i++;
            continue;       jumps to the next turn
        }
        i++;
    }

Careful with `continue` in a `while`: if the index's advance is at the end of the
body, `continue` skips it and the loop never ends. It is a common cause of
infinite loops.

## Infinite loops

Three causes, in order of frequency:

**Forgetting the advance.**

    while (i < n)
        sum += a[i];        i never changes

**Advancing in the wrong branch.** A `continue` that skips the `i++`.

**The condition never becoming false.** A `while (i != n)` where `i` jumps by two
and `n` is odd.

If a program hangs, Ctrl+C kills it. Then look for the variable that controls the
loop and check that it changes on **every** path.

## Nested loops

    i = 0;
    while (i < rows)
    {
        j = 0;
        while (j < columns)
        {
            table[i][j] = 0;
            j++;
        }
        i++;
    }

**The `j = 0` has to be inside the outer loop.** If it is outside, the inner loop
only runs on the first turn. It is a mistake that costs a lot of time to spot,
because the code looks right.

## Do not read out of bounds

    while (i < len && s[i] != c)

The order matters: test the limit **before** accessing. By the short-circuit of
`&&`, if `i >= len` then `s[i]` is never read.

The other way around, you would read a byte outside the array before finding out
that you should not.
