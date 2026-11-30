# Types and variables in C

## Declaring

    int     number;
    char    letter;
    double  decimal;

In C, a variable has to be **declared** before it is used, and its type is fixed.
Unlike the shell or Python, you cannot keep text in a variable declared as `int`.

## The types you will use

| type | holds | typical size |
|---|---|---|
| `char` | one character, or a small number | 1 byte |
| `int` | a whole number | 4 bytes |
| `unsigned int` | unsigned integer (positives only) | 4 bytes |
| `long` | a bigger integer | 8 bytes |
| `size_t` | a size or an index, never negative | 8 bytes |
| `double` | a number with decimals | 8 bytes |

`size_t` is the right type for counting things and indexing. It is what `strlen`
returns and what `malloc` receives. Using `int` for a size works until the size
passes two billion — and then it does not.

## The limits matter

A 4-byte `int` goes from **-2,147,483,648** to **2,147,483,647**.

That is not trivia: it is the source of real bugs. Adding 1 to the maximum does
not give the maximum plus one — it gives the minimum. It is called *overflow*,
and in C with signed types it is undefined behaviour.

libft's `ft_atoi` has to deal with this, and `INT_MIN` is the case almost
everybody gets wrong: `-INT_MIN` does not fit in an `int`.

## char is a number

    char c = 'A';
    printf("%d\n", c);     prints 65

A `char` holds a small number, and the ASCII table says which number corresponds
to which character. That is why this works:

    char upper = lower - 32;

and it is why `'0'` is not `0`: the character `'0'` is worth 48. To convert a
written digit into a number: `c - '0'`.

## Careful: char can be negative

On x86 Linux, `char` is **signed** and goes from -128 to 127. A byte with the
value 200 read as a `char` gives -56.

This bites in the functions that work with memory. That is why the real
signatures use `unsigned char`:

    void *memset(void *s, int c, size_t n);

and the implementation converts: `unsigned char *p = (unsigned char *)s;`

## Initialising

    int n;              undefined value — rubbish from whatever was in memory
    int n = 0;          a known value

An uninitialised local variable holds whatever was at that spot on the stack.
Reading that value is undefined behaviour, and the bugs that come from it are
among the hardest to find, because sometimes the rubbish is zero and the program
seems to work.

The 42 Norm requires declaring everything at the top of the function, and in that
structure the habit is to declare above and assign right below:

    int     i;

    i = 0;
