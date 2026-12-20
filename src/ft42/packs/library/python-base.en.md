# Python: syntax and data structures

## What disappears when you come from C

    print("hi")

There is no `#include`, no `main`, no compilation, no semicolon, no braces and no
type declaration. The file is the program:

    python3 hi.py

That does not mean Python is "easier C". It means it trades control for writing
speed, and both have their place.

## The indentation is the syntax

    if n > 0:
        print("positive")
        print("still inside the if")
    print("outside")

Where C uses braces, Python uses the **indentation**. It is not a convention: it
is the grammar. A wrong indent is a syntax error or, worse, a program that does
something else.

Use four spaces. Never mix tabs and spaces in the same file — in Python 3 it is an
error.

## The types exist, but are not declared

    n = 42          int
    x = 3.14        float
    s = "hi"        str
    b = True        bool
    nothing = None  NoneType

The variable has no type; the **value** does. `n = 42` and then `n = "hi"` is
legal, and it is a source of bugs C does not have.

Python's `int` does not overflow: there is no `INT_MAX`. An integer grows until
the memory runs out. It is a real difference from C, and a good one.

## The four structures

| structure | written | is |
|---|---|---|
| list | `[1, 2, 3]` | ordered, changeable |
| tuple | `(1, 2, 3)` | ordered, **not** changeable |
| dictionary | `{"a": 1}` | key → value |
| set | `{1, 2, 3}` | no duplicates, no order |

The list is what in C would be a dynamic array that manages the memory for you.
The dictionary is a hash table, and it is the language's most used structure.

## Slicing, which does not exist in C

    s = "abcdef"
    s[0]        'a'
    s[-1]       'f'       ← from the end
    s[1:3]      'bc'      ← from 1 to 3, not including 3
    s[:3]       'abc'
    s[2:]       'cdef'
    s[::-1]     'fedcba'  ← reversed

It works on lists, tuples and strings. `sys.argv[1:]` — the arguments without the
program's name — is the slice you will use most.

An index out of bounds raises `IndexError`; a **slice** out of bounds returns
whatever is there. `"ab"[5:]` is `""`, not an error.

## Strings do not change

    s = "hi"
    s[0] = "H"      TypeError

Like a `char *s = "hi"` in C, but with a clear error instead of a segfault. To
change it, you build another: `"H" + s[1:]`.

## Walking

    for item in list:
        print(item)

    for i, item in enumerate(list):
        print(i, item)

    for key in dictionary:
        print(key, dictionary[key])

Python's `for` is the `for each` — it walks the elements, not the indices. When
you need the index, `enumerate` gives you both.

Iterating a dictionary gives the **keys**, not the pairs. It is the most common
confusion.

## What there is not

**There is no `++`.** You write `n += 1`.

**There is no `switch`** until 3.10, which brought `match`. A chain of `if` or a
dictionary of functions does the job.

**There are no pointers.** But lists and dictionaries are passed by
**reference**: a function that does `list.append(1)` changes the caller's list.
Numbers and strings are not, because they do not change.
