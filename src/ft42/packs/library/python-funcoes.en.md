# Python: functions

## what it is

A function is a named block that takes values and returns one. In Python it is
also a **value**: it can be stored in a variable, passed to another function and
returned by one — and that is what makes it different from a function in C.

## how you write it

    def soma(a, b):
        return a + b

    def saudar(nome, saudacao="ola"):      argumento por omissão
        return f"{saudacao}, {nome}"

    def total(*numeros):                   quantos quiseres, num tuplo
        return sum(numeros)

    def configurar(**opcoes):              pares nome=valor, num dicionário
        return opcoes

    # annotations: what it takes and what it returns
    def divide(a: int, b: int) -> tuple[int, int]:
        return a // b, a % b

    q, r = divide(7, 2)                    desempacota os dois

    lambda x: x * 2                        função sem nome, de uma expressão

## how it works

**With no `return`, it returns `None`.** That is not an error: it is the value
"there is no value". A function that should return something and has no `return`
on some path returns `None` on that path, and the error shows up later and
somewhere else.

**Arguments are passed by reference to the object.** With a number or a text —
immutable — nothing the function does is visible outside. With a list or a
dictionary, the function touches the original. The rule that avoids surprises:
either the function **changes** what it receives and returns nothing, or it
**returns** something new and does not touch what it got.

**The default value is evaluated once.** At definition time, not on every call.
That is why `def f(lista=[])` is the classic trap: the same list is shared by
every call, and it grows. What you write is `def f(lista=None)` and, in the
body, `if lista is None: lista = []`.

**`*args` collects the extra positional arguments into a tuple; `**kwargs`
collects the named ones into a dictionary.** And at the call site the same
symbols do the opposite: `f(*lista)` spreads the list over the parameters,
`f(**dicionario)` spreads the pairs.

**Arguments can be passed by name.** `saudar(nome="ana")` is clearer than
`saudar("ana")` when there are three or four. A bare `*` in the parameter list
forces everything after it to be passed by name.

**A function is an object.** `f` is the function; `f()` is calling it. Passing
`f` without the parentheses is what makes `sorted(dados, key=len)` and
decorators possible.

**A function defined inside another sees the outer variables.** That is a
*closure*, and it is what makes a decorator work. To **change** an outer
variable you must say so: `nonlocal` for the enclosing function, `global` for
the module. Needing `global` is almost always a sign that the function should
return the value instead of storing it aside.

**The first line can be a description.** A *docstring* between triple quotes
lives in `funcao.__doc__` and is what `help()` shows. It is not a comment: it is
documentation the program carries with it.

**Annotations state the types.** In `def divide(a: int, b: int) -> tuple[int, int]`,
`a: int` is the type of the parameter and what comes after `->` is the type of the
result; a function that returns nothing says `-> None`. They are for the reader and
for `mypy`: Python does not check them when the program runs.

With a default value, the type comes before the `=`: `saudacao: str = "ola"`. In
`*numeros: int`, `int` is the type of **each** argument. `list[int] | None` means
"a list of integers or `None`".

## examples

    >>> def divide(a, b):
    ...     return a // b, a % b
    >>> q, r = divide(7, 2)
    >>> q, r
    (3, 1)

The mutable-default trap, and the fix:

    def mal(item, lista=[]):        # a MESMA lista em todas as chamadas
        lista.append(item)
        return lista

    def bem(item, lista=None):
        if lista is None:
            lista = []
        lista.append(item)
        return lista

As many arguments as you like, and spreading a list:

    >>> def total(*numeros):
    ...     return sum(numeros)
    >>> total(1, 2, 3)
    6
    >>> total(*[1, 2, 3])
    6

A function that takes another function:

    def aplicar(funcao, dados):
        return [funcao(x) for x in dados]

    >>> aplicar(abs, [-1, 2, -3])
    [1, 2, 3]

A closure, which is a function with memory:

    def contador():
        total = 0
        def incrementar():
            nonlocal total
            total += 1
            return total
        return incrementar

    >>> c = contador()
    >>> c(), c(), c()
    (1, 2, 3)

A decorator, which is a function that wraps another:

    def duplicado(funcao):
        def embrulho(*args, **kwargs):
            return funcao(*args, **kwargs) * 2
        return embrulho

    @duplicado
    def cinco():
        return 5

    >>> cinco()
    10

## common mistakes

| what you write | what happens | what you wanted |
|---|---|---|
| `def f(lista=[])` | the list is shared between calls | `def f(lista=None)` |
| forgetting the `return` | the function returns `None` | `return` on **every** path |
| `sorted(d, key=len())` | `TypeError`: you called the function | `key=len`, no parentheses |
| `f` when you meant `f()` | you keep the function, not the result | `f()` |
| `global` to return a value | hidden state, hard to test | `return` |
| `def f(a, b=1, c)` | `SyntaxError` | defaults come last |
| a function that changes **and** returns | the caller never knows which is which | pick one of the two |

## see also

- **Python: comprehensions and anonymous functions** — when a `lambda` is enough
- **Python: lists, dictionaries and sets** — why changing the argument is visible
- **Python: types, numbers and truth** — `None` and `is None`
- **functions in C** — the prototype, the return type and passing by value
- **function pointers** — passing a name here, a whole declaration there
