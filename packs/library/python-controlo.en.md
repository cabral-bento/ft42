# Python: conditions and loops

## what it is

The two decisions in any program: **whether** to do something (`if`) and **how
many times** to do it (`for`, `while`). In Python the block is defined by
indentation, not by braces — what a C compiler never checks is the syntax here.

## how you write it

    if condicao:
        ...
    elif outra:
        ...
    else:
        ...

    for item in colecao:        # percorre os elementos
        ...

    for i in range(5):          # 0 1 2 3 4
        ...

    for i in range(2, 10, 3):   # 2 5 8   (início, fim, passo)
        ...

    while condicao:
        ...

    break        sai do ciclo
    continue     salta para a próxima volta
    else:        no fim de um for/while: corre se NÃO houve break

## how it works

**`for` walks elements, not indices.** `for palavra in lista:` gives you the
words. When you need the index **and** the value, `enumerate`; when you need two
collections at once, `zip`. `for i in range(len(x))` exists but is almost never
what you want, and it is the mark of someone writing C in Python.

**`range(fim)` does not include the end.** `range(5)` gives 0 to 4 — five
values, which is the size of the thing. It is the same convention as slices, and
that is why `range(len(lista))` covers the list exactly.

**`range` does not build the list.** `range(10 ** 9)` is instant and costs no
memory: it generates numbers as it goes. To see the list, `list(range(5))`.

**There is no `do...while`.** You write it with `while True:` and a `break` at
the end when the condition fails. Longer to write, easier to read.

**There is no `switch`.** You use a chain of `elif`, or a dictionary of actions.
`match` exists since 3.10, but it is for patterns, not a replacement for C's
`switch`.

**A loop's `else` is the part nobody knows.** It runs when the loop finished
**without** a `break`. It is the exact answer to "I searched and did not find",
with no flag variable.

**`and`/`or` short-circuit in conditions**, and that is what makes
`if lista and lista[0] == 1:` safe — with an empty list the second test never
runs.

**Indentation is the block.** Four spaces, always, and mixing tabs with spaces
is `TabError`. In C a badly indented line is a human reading error; here it is a
program error — which, in practice, is safer.

## examples

    >>> for i, nome in enumerate(["ana", "bo"]):
    ...     print(i, nome)
    0 ana
    1 bo

    >>> for nome, idade in zip(["ana", "bo"], [30, 25]):
    ...     print(nome, idade)
    ana 30
    bo 25

Searching and knowing you did not find, with no flag:

    for n in numeros:
        if n < 0:
            print("tem negativo")
            break
    else:
        print("todos positivos")

Reading up to a sentinel, the `do...while` that does not exist:

    while True:
        linha = input()
        if linha == "fim":
            break
        print(linha)

Two questions about a whole collection:

    >>> any(n < 0 for n in [1, -2, 3])
    True
    >>> all(n < 0 for n in [1, -2, 3])
    False

A matrix, by rows and by columns:

    for linha in matriz:
        for valor in linha:
            print(valor, end=" ")
        print()

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `for i in range(len(l)): print(l[i])` | works, but it is C in disguise | `for item in l:` |
| `while x < 10:` without touching `x` | infinite loop | increment inside the loop |
| `for x in lista: lista.remove(x)` | skips elements | iterate a copy, `lista[:]` |
| `if x = 1:` | `SyntaxError` | `if x == 1:` |
| `range(1, 10)` expecting the 10 | stops at 9 | `range(1, 11)` |
| indenting with tabs and spaces | `TabError` | four spaces, always |
| `if lista[0] and lista:` | `IndexError` on an empty list | swap the two tests |

## see also

- **Python: lists, dictionaries and sets** — what the loops walk through
- **Python: comprehensions** — the loop that builds a list, in one line
- **Python: types, numbers and truth** — what is false in an `if`
- **loops in C** — the same thing with indices by hand
- **conditions in C** — and the `switch` that does not exist here
