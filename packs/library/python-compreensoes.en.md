# Python: comprehensions and anonymous functions

## what it is

A comprehension is a loop that **builds** a collection, written as one
expression. It says what you want at the end, instead of describing the steps to
get there.

## how you write it

    [f(x) for x in dados]                  lista
    [f(x) for x in dados if cond(x)]       lista, filtrada
    {k: v for k, v in pares}               dicionário
    {f(x) for x in dados}                  conjunto
    (f(x) for x in dados)                  gerador: não constrói nada

    [a if cond else b for x in dados]      escolha dentro da compreensão
    [f(x) for linha in m for x in linha]   dois ciclos, de fora para dentro

    lambda x: x * 2                        função sem nome, de uma expressão
    sorted(dados, key=lambda p: p[1])      ordenar por um campo
    sum(x * x for x in dados)              gerador como argumento

## how it works

**You read it from the middle outwards.** `[int(x) for x in linha.split()]` is
"for each `x` in what `split` gave, put `int(x)` in the list". The part written
first — the `int(x)` — is the part read second.

**`if` filters; `if/else` chooses.** `[x for x in d if x > 0]` drops elements.
`[x if x > 0 else 0 for x in d]` keeps them all and swaps some for others. They
sit in different places in the expression and do different things, and confusing
them is the most common mistake.

**Two loops are written in the order they would nest.**
`[x for linha in m for x in linha]` has `for linha` outside and `for x` inside —
the same order as two normal `for`s, on one line.

**With parentheses instead of brackets, nothing is built.** `(x * x for x in d)`
is a **generator**: it produces one value at a time, as someone asks. For `sum`,
`any`, `all`, `max` and a `for`, that is what you want — it saves the whole
intermediate list. To walk it twice it is useless: a generator is exhausted
once.

**`lambda` is a one-expression function with no name.** It exists for `sorted`'s
`key=`, for `map`/`filter` and for little else. If it needs an `if`, a variable
or two lines, write a `def` — which has a name and shows up in tracebacks.

**`key=` sorts by a derived value.** `sorted(nomes, key=len)` sorts by length;
`sorted(pares, key=lambda p: p[1])` by the second column; and a tuple sorts by
several criteria at once: `key=lambda p: (-p[1], p[0])` is "by count, largest
first, and by name on ties".

**A comprehension does not replace every loop.** If the body has two statements,
if there is a `break`, or if what matters is the effect and not the result, the
plain loop is clearer. Nesting three comprehensions is writing code that even
its author cannot read next week.

## examples

    >>> numeros = [1, -2, 3, -4]
    >>> [x * 2 for x in numeros]
    [2, -4, 6, -8]
    >>> [x for x in numeros if x > 0]
    [1, 3]
    >>> [x if x > 0 else 0 for x in numeros]
    [1, 0, 3, 0]

Converting a line of numbers, the first thing you do to any input:

    numeros = [int(x) for x in input().split()]

A dictionary from two lists, and an inverted dictionary:

    >>> dict(zip(["a", "b"], [1, 2]))
    {'a': 1, 'b': 2}
    >>> precos = {"pao": 1, "leite": 2}
    >>> {valor: chave for chave, valor in precos.items()}
    {1: 'pao', 2: 'leite'}

A real matrix, and why the short form is wrong:

    >>> [[0] * 3 for _ in range(2)]       # duas listas independentes
    [[0, 0, 0], [0, 0, 0]]
    >>> m = [[0] * 3] * 2                 # a MESMA lista, duas vezes
    >>> m[0][0] = 9
    >>> m
    [[9, 0, 0], [9, 0, 0]]

Transposing, with `zip` and unpacking:

    >>> list(zip(*[[1, 2, 3], [4, 5, 6]]))
    [(1, 4), (2, 5), (3, 6)]

Summing without building the list in between:

    >>> sum(x * x for x in range(1000000))
    333332833333500000

Sorting by count, largest first, and by name on ties:

    for palavra, quantas in sorted(contagem.items(), key=lambda p: (-p[1], p[0])):
        print(palavra, quantas)

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `[x for x in d if x > 0 else 0]` | `SyntaxError` | `[x if x > 0 else 0 for x in d]` |
| `[[0] * 3] * 2` | two references to one row | `[[0] * 3 for _ in range(2)]` |
| `g = (x for x in d)` walked twice | the second time gives nothing | `list(...)`, if it is to be repeated |
| `[print(x) for x in d]` | works, and leaves a list of `None` | a plain `for` |
| `sorted(d, key=lambda p: p[1])` on a list of numbers | `TypeError` | `sorted(d)` |
| a `lambda` with three lines of logic | unreadable, nameless in errors | a `def` |
| `[f(x) for x in d]` only for the effect | builds the list for nothing | a plain `for` |

## see also

- **Python: lists, dictionaries and sets** — what a comprehension builds
- **Python: conditions and loops** — the long form of the same thing
- **Python: functions** — when the `lambda` has to be a `def`
- **Python: iterators and generators** — what the `(...)` returns, underneath
