# Python: text and formatting

## what it is

A `str` is an **immutable** sequence of characters. Everything that looks like
it changes a text returns a new one — and that is the difference that most
catches people coming from C, where a `char *` is changed in place.

## how you write it

    "ola"  'ola'           as duas aspas valem o mesmo
    """três
    linhas"""              texto com mudanças de linha dentro

    f"{nome} tem {idade}"  f-string: a expressão vai dentro das chaves
    f"{x:.2f}"             duas casas decimais
    f"{x:5d}"              inteiro alinhado à direita em 5 colunas
    f"{s:<10}"             texto alinhado à esquerda em 10 colunas
    f"{n:,}"               1234567 -> 1,234,567

    s.upper()  s.lower()  s.strip()  s.replace(a, b)
    s.split(",")  ",".join(lista)
    s.find("x")   -> índice, ou -1
    s.startswith("ab")  s.endswith(".c")
    s[0]  s[-1]  s[1:3]  s[::-1]
    len(s)  "x" in s

## how it works

**Text does not change.** `s.upper()` returns another text; `s` stays the same.
There is no `s[0] = "A"` — that raises `TypeError`. To change one character you
build a new text: `"A" + s[1:]`.

That looks wasteful and it is a protection: a text can be a dictionary key and
can be shared by half the program without anyone having to copy it just in case.

**`+` glues, `join` assembles.** Gluing in a loop (`s += x`) creates a new text
every time round, and a thousand rounds means a thousand texts. `join` walks the
list once and allocates once: `"".join(partes)`.

**`split()` with no argument is special.** It splits on any run of spaces, tabs
and newlines, and ignores the ones at the ends: `"  a  b "` gives `['a', 'b']`.
With an argument (`split(",")`) it splits exactly on that separator, and
`"a,,b".split(",")` gives `['a', '', 'b']` — the empty field counts.

**`strip()` does not only remove spaces.** `strip(".,")` removes any of those
characters from both ends, as long as there are any. It is not a `replace`: it
only touches the ends.

**`find` returns `-1`; `index` raises `ValueError`.** The difference is "it may
not be there" against "it must be there", the same as `get` and `[]` on
dictionaries.

**f-strings are the current way.** The old `%` (`"%d" % n`) and `.format()`
still work, but the f-string puts the expression where you read it. And what
comes after the colon is the same mini-language as `printf`: `:.2f`, `:5d`,
`:<10`, `:>10`, `:^10`, `:08.3f`.

**A character is a text of length 1.** There is no `char` type. `s[0]` returns a
`str`, and for the number you use `ord()`.

**`len()` counts characters, not bytes.** `len("ção")` is 3, and
`len("ção".encode())` is 5 — because in UTF-8 the `ç` and the `ã` take two bytes
each. In C, `strlen` counts bytes and a `ç` counts twice.

## examples

    >>> nome, idade = "ana", 30
    >>> f"{nome} tem {idade}"
    'ana tem 30'
    >>> f"{nome:>8}|"
    '     ana|'
    >>> f"{3.14159:.2f}"
    '3.14'

Splitting and assembling, which is half of all text work:

    >>> "a,b,c".split(",")
    ['a', 'b', 'c']
    >>> "-".join(["a", "b", "c"])
    'a-b-c'
    >>> " ola  mundo ".split()
    ['ola', 'mundo']

Cleaning a line read from a file:

    linha = linha.strip()            # tira a mudança de linha e os espaços
    campos = [c.strip() for c in linha.split(",")]

Searching without blowing up:

    >>> "ficheiro.c".find(".")
    8
    >>> "ficheiro.c".find("z")
    -1
    >>> "ficheiro.c".endswith(".c")
    True

Building text in a loop, the right way:

    partes = []
    for linha in linhas:
        partes.append(linha.upper())
    resultado = "\n".join(partes)

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `s[0] = "A"` | `TypeError` | `s = "A" + s[1:]` |
| `s.upper()` expecting `s` to change | `s` stays the same | `s = s.upper()` |
| `s += x` inside a big loop | slow, many allocations | `"".join(partes)` |
| `s.strip(".c")` to drop the extension | removes **letters**, not the suffix | `s[:-2]`, or `removesuffix(".c")` |
| `"a,,b".split(",")` expecting 2 fields | gives 3, one empty | filter the empty ones |
| `s.index("z")` with no guarantee | `ValueError` | `s.find("z")` and test for `-1` |
| `print("c:\novo")` | the `\n` is a newline | `r"c:\novo"` |
| `str(lista)` to print a list | shows quotes and commas | `" ".join(lista)` |

## see also

- **Python: types, numbers and truth** — the conversions and `:.2f`
- **Python: lists, dictionaries and sets** — what `split` returns
- **Python: comprehensions** — turning every word into a line
- **strings in C** — the `'\0'`, `strlen`, and why all of this hurts there
- **ft_printf** — the same formatting mini-language, written by hand
