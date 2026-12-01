# Python: lists, dictionaries and sets

## what it is

The four collections that solve almost everything: **list** (ordered, mutable),
**tuple** (ordered, immutable), **dictionary** (key-value pairs) and **set**
(no order, no duplicates).

## how you write it

    [1, 2, 3]              list    ordenada, mutável
    (1, 2, 3)              tuple   ordenada, imutável
    {"a": 1, "b": 2}       dict    chave -> valor
    {1, 2, 3}              set     sem repetidos, sem ordem

    lista[0]               primeiro
    lista[-1]              último
    lista[1:3]             do 1 ao 2 (o fim não entra)
    lista[::-1]            ao contrário
    len(lista)             quantos
    x in lista             pertence?

## how it works

**A list is a growable array of references.** `append` is cheap, `insert(0, x)`
is expensive (it shifts everything), and `x in lista` walks the whole list — for
fast membership you use a set or a dictionary.

**Negative indices count from the end.** `lista[-1]` is the last and
`lista[-2]` the one before. In C that would be `lista[len - 1]`, and `lista[-1]`
would be somebody else's memory.

**Slices never overflow.** `lista[1:3]` gives a **new** list with elements 1 and
2 — the end is excluded, as in `range`. And `lista[5:99]` on a three-element
list gives `[]` instead of an error. But `lista[99]` **does** raise
`IndexError`: the slice forgives, the index does not.

**A tuple is the same thing without changes.** You use it for what must not
change, and to return several values from a function: `return x, y` returns a
tuple, and the caller writes `a, b = f()`. That is unpacking, and it is what
makes `a, b = b, a` swap two variables in one line, with no temporary.

**A dictionary is a hash table.** Looking up by key is immediate, whatever the
size — it is the structure that turns a search loop into one line. Keys must be
immutable (text, number, tuple); a list cannot be a key. Since Python 3.7
insertion order is preserved.

**`d[chave]` raises `KeyError`; `d.get(chave, omissão)` does not.** That is the
difference between "it must be there" and "if it is not, I use this", and
choosing wrong is the most common mistake with dictionaries.

**A set has no duplicates and no order.** `set(lista)` is the shortest way to
remove duplicates — and it loses the order. The operations are the mathematical
ones: `a | b` union, `a & b` intersection, `a - b` difference.

**Assignment does not copy.** `b = a` gives another name to the **same** list:
touching `b` changes `a`. To copy, `a[:]` or `list(a)`; to copy lists inside
lists, `copy.deepcopy`. It is the same as two C pointers into one block — except
here there is no `*` warning you.

## examples

    >>> nomes = ["ana", "bo", "cid"]
    >>> nomes[0], nomes[-1]
    ('ana', 'cid')
    >>> nomes[1:]
    ['bo', 'cid']
    >>> nomes[::-1]
    ['cid', 'bo', 'ana']

Sorting without destroying the original, and sorting by destroying it:

    >>> sorted(nomes)          # devolve uma lista nova
    ['ana', 'bo', 'cid']
    >>> nomes.sort()           # muda a lista e devolve None
    >>> nomes
    ['ana', 'bo', 'cid']

Counting occurrences with a dictionary:

    contagem = {}
    for palavra in texto.split():
        contagem[palavra] = contagem.get(palavra, 0) + 1

Walking a dictionary by value, largest first:

    for chave, valor in sorted(contagem.items(), key=lambda par: -par[1]):
        print(chave, valor)

Removing duplicates, with and without order:

    >>> list(set([3, 1, 3, 2]))        # rápido, ordem perdida
    [1, 2, 3]
    >>> dict.fromkeys([3, 1, 3, 2])    # ordem preservada
    {3: None, 1: None, 2: None}

Aliasing, the mistake that raises no error:

    >>> a = [1, 2]
    >>> b = a
    >>> b.append(3)
    >>> a
    [1, 2, 3]

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `lista = lista.sort()` | `lista` becomes `None` | `lista.sort()` alone, or `sorted(lista)` |
| `lista.append([1, 2])` to join two | puts the list **inside** | `lista.extend([1, 2])` |
| `b = a` and then touching `b` | `a` changes too | `b = a[:]` |
| `d["x"]` without knowing it exists | `KeyError` | `d.get("x", 0)` |
| `for x in lista: lista.remove(x)` | skips elements | build a new list |
| `{}` expecting an empty set | it is an empty **dictionary** | `set()` |
| `lista[len(lista)]` | `IndexError` | `lista[-1]` |

## see also

- **Python: types, numbers and truth** — why `if lista:` means "not empty"
- **Python: comprehensions** — the short way to build lists and dictionaries
- **Python: control flow** — walking collections with `for`, `enumerate`, `zip`
- **arrays in C** — the same index, without the safety net
- **linked lists** — what a dictionary uses underneath when keys collide
