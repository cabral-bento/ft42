# Arithmetic and logical operators

## Arithmetic

| operator | does |
|---|---|
| `+` `-` `*` | add, subtract, multiply |
| `/` | divide |
| `%` | remainder of the division |

## Integer division truncates

    7 / 2       gives 3, not 3.5

With two integers, the division is integer and the decimal part is **discarded**,
not rounded.

To get decimals, at least one side has to be a `double`:

    7 / 2.0         3.5
    (double)7 / 2   3.5

This is a frequent cause of wrong results in averages and percentages.

## The remainder is more useful than it looks

    n % 2 == 0      n is even
    n % 10          n's last digit
    n / 10          n without its last digit

Those last two lines are the engine of any function that prints a number digit by
digit — `ft_putnbr`, `ft_itoa`, `ft_printf`'s `%d`.

**With negatives, the remainder's sign follows the dividend:** `-7 % 2` gives
`-1`. That is why these functions handle the sign separately before they start
dividing.

## Comparison

| operator | tests |
|---|---|
| `==` | equal |
| `!=` | different |
| `<` `>` `<=` `>=` | order |

**`=` assigns, `==` compares.** `if (n = 0)` assigns zero to `n` and is always
false; `if (n == 0)` compares. The compiler warns with `-Wall`, and that is why
`-Werror` is your friend.

## Logical

| operator | is true when |
|---|---|
| `&&` | both sides are true |
| `\|\|` | at least one is |
| `!` | the side is false |

## Short-circuit: this protects you

`&&` and `||` **stop as soon as the result is known**.

    if (p != NULL && p->value == 1)

If `p` is NULL, the right-hand side is never evaluated, and the program does not
crash. If the order were reversed, it would.

It is the most used idiom in C for checking before using:

    if (s && s[0])              s exists and is not empty
    if (i < len && str[i])      does not read out of bounds

## In C there is no boolean type (in 42 projects)

Zero is false; **any other value** is true.

    if (strcmp(a, b))           true when they are DIFFERENT

It is the classic trap: `strcmp` returns `0` when the strings are equal, so
`if (strcmp(a, b))` fires when they differ. Write `if (strcmp(a, b) == 0)` when
you mean "equal".

## Increment

    i++     uses the value, then increments
    ++i     increments, then uses the value

    s[i++] = c;     writes to s[i] and then advances
    s[++i] = c;     advances and then writes

Both appear in real C code. When the difference does not matter, pick the more
readable one; when it does, write two lines instead of being clever.
