# Python: modules and the standard library

## what it is

A module is a `.py` file. Importing it runs it once and gives you access to what
it defines. The standard library is the set of modules that ship with Python —
and the reason you almost never need to install anything.

## how you write it

    import math                    o módulo todo
    math.sqrt(9)

    from math import sqrt          um nome só
    sqrt(9)

    import collections as c        com outro nome
    c.Counter("aba")

    if __name__ == "__main__":     só corre quando é o programa principal
        main()

    python3 -m modulo              correr um módulo como programa

## how it works

**Importing runs the file, once.** On the first import the module is executed
top to bottom; after that it comes from the cache (`sys.modules`). That is why a
`print` at the top of a module appears only once — and why code with effects at
module level is a bad idea.

**`__name__` tells you how the file was called.** Run directly
(`python3 x.py`), it is `"__main__"`; imported, it is `"x"`. The
`if __name__ == "__main__":` is what makes one file useful both ways: a library
you import and a program you run.

**What you import is a name, not a copy.** `from m import f` gives you the same
function; changing it in one place is visible in the other.

**The search order is `sys.path`:** the script's folder first, then the system
ones. A file of yours called `json.py` becomes the `json` module — and the
program breaks in places that have nothing to do with it.

**A circular import either breaks or gives you half a module.** If `a` imports
`b` and `b` imports `a`, one of them gets the other mid-initialisation. The way
out is to move what is shared into a third module.

**The standard library is huge, and these are the modules you actually use:**

| module | for |
|---|---|
| `sys` | `argv`, `stdin`, `stdout`, `stderr`, `exit` |
| `os` | environment, processes, low-level file operations |
| `pathlib` | paths, as objects |
| `math` | `sqrt`, `floor`, `ceil`, `pi`, `inf` |
| `random` | random numbers — with `seed` to make them repeatable |
| `collections` | `Counter`, `defaultdict`, `deque`, `namedtuple` |
| `itertools` | `chain`, `combinations`, `product`, `groupby` |
| `re` | regular expressions |
| `json` / `csv` | data formats |
| `datetime` / `time` | dates and clocks |
| `argparse` | command-line arguments, with `--help` for free |
| `subprocess` | running other programs |
| `unittest` | tests, with nothing to install |

**`Counter` is the counting dictionary, already written.** `Counter(palavras)`
counts everything in one line, and `.most_common(3)` gives the three most
frequent, sorted.

**`defaultdict` creates the missing value.** `defaultdict(list)` removes the
`if chave not in d: d[chave] = []` from every grouping.

**A regular expression is a language inside the language.** `re.search` finds,
`re.findall` finds all, `re.sub` replaces. You write it with `r"..."` so the
backslashes are not interpreted twice.

## examples

A file that is both a library and a program:

    def dobro(n):
        return n * 2

    if __name__ == "__main__":
        print(dobro(21))

Counting without writing the loop:

    >>> from collections import Counter
    >>> Counter("abracadabra").most_common(2)
    [('a', 5), ('b', 2)]

Grouping without the first-time `if`:

    >>> from collections import defaultdict
    >>> por_letra = defaultdict(list)
    >>> for nome in ["ana", "bo", "ava"]:
    ...     por_letra[nome[0]].append(nome)
    >>> dict(por_letra)
    {'a': ['ana', 'ava'], 'b': ['bo']}

Repeatable random numbers, which is what a test needs:

    >>> import random
    >>> random.seed(42)
    >>> random.randint(1, 100)
    82

Combining and chaining:

    >>> from itertools import combinations, chain
    >>> list(combinations("abc", 2))
    [('a', 'b'), ('a', 'c'), ('b', 'c')]
    >>> list(chain([1, 2], [3]))
    [1, 2, 3]

Regular expressions, the useful minimum:

    >>> import re
    >>> re.findall(r"\d+", "tem 3 gatos e 12 caes")
    ['3', '12']
    >>> re.sub(r"\s+", " ", "muito    espaco")
    'muito espaco'
    >>> bool(re.fullmatch(r"[a-z]+@[a-z]+\.[a-z]{2,}", "ana@exemplo.pt"))
    True

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| a file of yours called `json.py` | hides the system module | another name |
| loose code at the top of a module | runs on import | inside `if __name__` |
| `from m import *` | fills the namespace with you do not know what | explicit names |
| `import a` in `b` and `import b` in `a` | `ImportError` halfway | a third module |
| `random` with no `seed` in a test | the test fails now and then | `random.seed(n)` |
| `re.match` expecting a search | it only matches at the **start** | `re.search` |
| `re` to split a CSV | a regex that grows forever | the `csv` module |

## see also

- **Python: files and paths** — `pathlib`, `json` and `csv`
- **Python: automated tests** — `unittest`, which is also a module
- **Python: virtual environments and packages** — what to do when it does **not** ship
- **Python: comprehensions** — the alternative to half of `itertools`
- **regular expressions** — the same language, in `grep -E` and `sed`
