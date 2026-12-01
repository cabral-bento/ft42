# Python: types, numbers and truth

## what it is

In Python everything is an object and every object has a type. You don't declare
the type — it comes from the value — but it is there, and it decides what each
operation does.

## how you write it

    42          int      integer, no size limit
    3.14        float    64-bit floating point
    "ola"       str      text, immutable
    True False  bool     an int underneath: True == 1
    None        NoneType "there is no value"

    int("42")     42        text -> integer
    float("3.5")  3.5       text -> real
    str(42)       "42"      anything -> text
    int(3.9)      3         truncates, does not round

## how it works

**The type comes from the value, not from a declaration.** `x = 42` makes `x` an
`int`; `x = "42"` makes it a `str`. The same variable can change type, and that
is not an error — it is the language.

**What does not mix raises an error, and that is a feature.** `"2" + 2` raises
`TypeError` instead of inventing a result. C warns about nothing when you add
incompatible things; here the program stops and tells you where.

**There are two divisions.** `/` always gives a `float`, even when it divides
exactly: `4 / 2` is `2.0`. `//` gives integer division, rounded **down**:
`7 // 2` is `3` and `-7 // 2` is `-4`, not `-3`. In C, `-7 / 2` is `-3`: C
truncates towards zero, Python rounds down. This is what catches people coming
from C.

**`%` follows the same rule**, so the remainder takes the sign of the divisor:
`-7 % 2` is `1`. In C it is `-1`.

**Integers do not overflow.** `2 ** 1000` is an exact number with 302 digits.
There is no `long long`, no limit, no undefined behaviour — only memory.

**Floats are binary, so they lie a little.** `0.1 + 0.2` gives
`0.30000000000000004`, exactly as in C: `0.1` does not exist in binary, just as
`1/3` does not exist in decimal. Compare with a margin, never with `==`.

**Truth is not only `True`.** In an `if`, these values are false: `False`,
`None`, `0`, `0.0`, `""`, `[]`, `{}`, `()`. Everything else is true. That is why
`if items:` means "if the list is not empty".

**`==` compares values, `is` compares identity.** `is` answers "is it the same
object?". You use it with `None` (`if x is None`) and with almost nothing else.

## examples

    >>> 7 / 2
    3.5
    >>> 7 // 2
    3
    >>> 7 % 2
    1
    >>> -7 // 2
    -4
    >>> 2 ** 10
    1024
    >>> divmod(7, 2)
    (3, 1)

Formatting a real with two decimals, which is almost always what you print:

    >>> preco = 2 / 3
    >>> f"{preco:.2f}"
    '0.67'

Converting what comes from outside, safely:

    texto = input()
    if texto.strip().lstrip("-").isdigit():
        numero = int(texto)
    else:
        print("não é um inteiro")

Characters are numbers, as in C:

    >>> ord("A")
    65
    >>> chr(97)
    'a'

And the bases:

    >>> bin(10), hex(255), oct(8)
    ('0b1010', '0xff', '0o10')
    >>> int("ff", 16)
    255

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `"2" + 2` | `TypeError` | `int("2") + 2` |
| `media = soma / 2` expecting an integer | you get `2.0`, with the `.0` showing | `soma // 2`, or formatting |
| `int("3.5")` | `ValueError` | `int(float("3.5"))` |
| `if 0.1 + 0.2 == 0.3:` | never runs | `abs(a - b) < 1e-9` |
| `if x == None:` | works, but slow and fragile | `if x is None:` |
| `-7 % 2` expecting `-1` | gives `1` | that is Python's rule, not a bug |
| `5 / 0` | `ZeroDivisionError` | test the divisor first |

## see also

- **Python: syntax and data structures** — where this fits
- **Python: text and formatting** — f-strings and the `str` methods
- **types in C** — the same idea, with the declaration in sight
- **integers and overflow** — why this hurts in C and not here
