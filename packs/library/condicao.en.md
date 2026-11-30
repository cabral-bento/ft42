# Conditions

## if, else if, else

    if (n > 0)
        positive();
    else if (n < 0)
        negative();
    else
        zero();

The braces are optional when the body is a single statement — but put them
whenever there is more than one, and many people put them always.

## The missing-braces mistake

    if (n > 0)
        a();
        b();        ← runs ALWAYS, it is not part of the if

The indentation misleads; the compiler only looks at the next statement. With
braces, there is no doubt:

    if (n > 0)
    {
        a();
        b();
    }

## The extra semicolon

    if (n > 0);
        a();        ← runs always

The `;` closes the `if` with an empty body. The compiler warns with `-Wall`, and
it is one more reason for `-Werror`.

## The ternary operator

    max = (a > b) ? a : b;

It reads: if `a > b`, then `a`, otherwise `b`. It is an **expression**, so it can
sit on the right-hand side of an assignment or inside a `return`:

    return (n < 0 ? -n : n);

Use it when the alternative is a four-line `if` to pick between two values. Do
not nest it: two nested ternaries are unreadable.

The 42 Norm allows it.

## switch

    switch (c)
    {
        case 'a':
            do_a();
            break;
        case 'b':
            do_b();
            break;
        default:
            other();
    }

**The `break` is not optional.** Without it, execution continues into the next
case — it is called *fall-through* and it is almost always a bug.

`switch` only works with integers and characters, not with strings. To dispatch
on a string, it is a chain of `if` with `strcmp`.

## Check before you use

The most important idiom in C:

    if (s == NULL)
        return (NULL);

A function that receives a pointer checks it before following it. Following a
null pointer is an immediate segfault.

With the short-circuit of `&&`, that is written on one line:

    if (!s || !s[0])
        return (0);

`!s` is true when `s` is NULL. If it is, the right-hand side is never evaluated.

## Comparing against a constant

Some people write `if (0 == n)` instead of `if (n == 0)`, so that a `=` written
by mistake is a compile error instead of an assignment. It is called a Yoda
condition.

With `-Wall -Werror`, the compiler already warns you, so write the natural form.
